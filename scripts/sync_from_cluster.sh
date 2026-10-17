#!/usr/bin/env bash
# Pull the latest cluster results to this machine (run whenever the laptop is online + VPN).
#   newest DB backup      -> data/snapshots/
#   processed listings    -> data/processed/cluster/
#   LLM answers           -> data/interim/llm/
#   historic database     -> data/historic/
#   silver labels + eval  -> data/labels/, data/processed/cluster/
set -euo pipefail
cd "$(dirname "$0")/.."

kubectl apply -f k8s/sync-pod.yml >/dev/null
kubectl wait --for=condition=Ready pod/mietcheck-sync --timeout=120s >/dev/null
trap 'kubectl delete pod mietcheck-sync --wait=false >/dev/null' EXIT

copy() {  # remote local
  if kubectl exec mietcheck-sync -- test -e "$1"; then
    mkdir -p "$(dirname "$2")"
    kubectl cp "mietcheck-sync:$1" "$2" >/dev/null && echo "  $1 -> $2"
  else
    echo "  (missing) $1"
  fi
}

LATEST=$(kubectl exec mietcheck-sync -- sh -c 'ls -1 /backup/mietcheck-*.db 2>/dev/null | tail -1' || true)
[ -n "$LATEST" ] && copy "$LATEST" "data/snapshots/$(basename "$LATEST")"
copy /backup/processed/listings.parquet data/processed/cluster/listings.parquet
copy /backup/processed/nightly_summary.json data/processed/cluster/nightly_summary.json
copy /backup/llm/answers.jsonl data/interim/llm/answers.jsonl
copy /backup/historic-latest.db data/historic/historic-latest.db
copy /backup/labels/answers.jsonl data/labels/silver/answers.jsonl
copy /backup/labels/labels_qwen72b.csv data/labels/labels_qwen72b.csv
copy /backup/processed/extraction_eval.csv data/processed/cluster/extraction_eval.csv
copy /backup/processed/extraction_disagreements.csv data/processed/cluster/extraction_disagreements.csv
