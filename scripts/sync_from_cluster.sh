#!/usr/bin/env bash
# Pull the latest cluster results to this Mac (VPN required). Copies only, computes nothing.
# Destination: $MIETCHECK_SYNC_DIR (default ~/MietCheck-data, outside the Desktop folder so the
# daily LaunchAgent may write there); `make api|app` read the processed data from there.
#   newest DB backup      -> snapshots/
#   processed results     -> processed/ (listings, collection, model, history, time on market, ...)
#   LLM answers           -> interim/llm/
#   historic database     -> historic/
#   silver labels + eval  -> labels/, processed/cluster/
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="${MIETCHECK_SYNC_DIR:-$HOME/MietCheck-data}"
# The pod manifest sits next to this script when installed for the LaunchAgent.
POD_MANIFEST="$HERE/sync-pod.yml"
[ -f "$POD_MANIFEST" ] || POD_MANIFEST="$HERE/../k8s/sync-pod.yml"

kubectl delete pod mietcheck-sync --ignore-not-found --wait=true >/dev/null  # leftover of a previous run
kubectl apply -f "$POD_MANIFEST" >/dev/null
kubectl wait --for=condition=Ready pod/mietcheck-sync --timeout=120s >/dev/null
trap 'kubectl delete pod mietcheck-sync --wait=false >/dev/null' EXIT

copy() {  # remote local; kubectl cp can truncate large files silently, so sizes are checked
  if ! kubectl exec mietcheck-sync -- test -e "$1"; then
    echo "  (missing) $1"
    return
  fi
  mkdir -p "$(dirname "$2")"
  local remote_size local_size
  remote_size=$(kubectl exec mietcheck-sync -- stat -c %s "$1")
  for attempt in 1 2 3; do
    kubectl cp --retries=5 "mietcheck-sync:$1" "$2.part" >/dev/null 2>&1 || true
    local_size=$(wc -c < "$2.part" 2>/dev/null | tr -d ' ' || echo 0)
    if [ "$local_size" = "$remote_size" ]; then
      mv "$2.part" "$2"
      echo "  $1 -> $2"
      return
    fi
    echo "  retry $attempt: $1 ($local_size of $remote_size bytes)"
  done
  rm -f "$2.part"
  echo "  FAILED $1" >&2
  return 1
}

LATEST=$(kubectl exec mietcheck-sync -- sh -c 'ls -1 /backup/mietcheck-*.db 2>/dev/null | tail -1' || true)
[ -n "$LATEST" ] && copy "$LATEST" "$DEST/snapshots/$(basename "$LATEST")"
for f in listings.parquet feature_priors.json nightly_summary.json collection.json \
         model.json rent_history.json time_on_market.json mietspiegel_change.json; do
  copy "/backup/processed/$f" "$DEST/processed/$f"
done
copy /backup/llm/answers.jsonl "$DEST/interim/llm/answers.jsonl"
copy /backup/historic-latest.db "$DEST/historic/historic-latest.db"
copy /backup/labels/answers.jsonl "$DEST/labels/silver/answers.jsonl"
copy /backup/processed/extraction_eval.csv "$DEST/processed/cluster/extraction_eval.csv"
copy /backup/processed/extraction_disagreements.csv "$DEST/processed/cluster/extraction_disagreements.csv"
echo "synced to $DEST"
