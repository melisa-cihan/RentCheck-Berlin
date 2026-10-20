#!/usr/bin/env bash
# Pull the latest cluster results to this machine (run whenever the laptop is online + VPN).
#   newest DB backup      -> data/snapshots/
#   processed results     -> data/processed/ (listings, collection, model, history, time on market)
#   LLM answers           -> data/interim/llm/
#   historic database     -> data/historic/
#   silver labels + eval  -> data/labels/, data/processed/cluster/
set -euo pipefail
cd "$(dirname "$0")/.."

kubectl delete pod mietcheck-sync --ignore-not-found --wait=true >/dev/null  # leftover of a previous run
kubectl apply -f k8s/sync-pod.yml >/dev/null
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
[ -n "$LATEST" ] && copy "$LATEST" "data/snapshots/$(basename "$LATEST")"
# Processed results go straight to data/processed/, where the apps read them.
for f in listings.parquet feature_priors.json nightly_summary.json collection.json \
         model.json rent_history.json time_on_market.json mietspiegel_change.json; do
  copy "/backup/processed/$f" "data/processed/$f"
done
copy /backup/llm/answers.jsonl data/interim/llm/answers.jsonl
copy /backup/historic-latest.db data/historic/historic-latest.db
copy /backup/labels/answers.jsonl data/labels/silver/answers.jsonl
copy /backup/labels/labels_qwen72b.csv data/labels/labels_qwen72b.csv
copy /backup/processed/extraction_eval.csv data/processed/cluster/extraction_eval.csv
copy /backup/processed/extraction_disagreements.csv data/processed/cluster/extraction_disagreements.csv
