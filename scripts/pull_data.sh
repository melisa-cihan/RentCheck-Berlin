#!/usr/bin/env bash
# Download a consistent snapshot of the collector database to data/snapshots/.
# Uses SQLite's online backup inside the pod, so the collector keeps running.
set -euo pipefail
cd "$(dirname "$0")/.."

POD=$(kubectl get pod -l app=mietcheck,role=collector -o jsonpath='{.items[0].metadata.name}')
STAMP=$(date -u +%Y%m%d-%H%M)
REMOTE=/data/snapshot.db
kubectl exec "$POD" -- /data/venv/bin/python -c \
  "import sqlite3; s=sqlite3.connect('/data/app/data/raw/mietcheck.db'); d=sqlite3.connect('$REMOTE'); s.backup(d); d.close()"
mkdir -p data/snapshots
kubectl cp "$POD:$REMOTE" "data/snapshots/mietcheck-$STAMP.db"
kubectl exec "$POD" -- rm -f "$REMOTE"
kubectl cp "$POD:/data/app/data/raw/status.json" "data/snapshots/status-$STAMP.json"
echo "Saved data/snapshots/mietcheck-$STAMP.db"
