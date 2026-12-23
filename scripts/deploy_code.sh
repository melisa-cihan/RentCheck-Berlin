#!/usr/bin/env bash
# Copy the current code to the cluster, restart the collector and (if deployed) the web app.
#   /data/app          (data volume)   used by the collector and historic containers
#   /backup/app        (shared volume) used by the nightly CronJobs
# Usage: scripts/deploy_code.sh
set -euo pipefail
cd "$(dirname "$0")/.."

POD=$(kubectl get pod -l app=mietcheck,role=collector -o jsonpath='{.items[0].metadata.name}')
SHARED=/data/app/data/backup/app   # the shared volume is mounted at data/backup in this pod

echo "Syncing code into ${POD}:/data/app and the shared volume"
# The front ends are replaced completely: a page deleted here would still be built there.
# Ship committed reference data (data/reference) but no local raw/interim/processed data.
COPYFILE_DISABLE=1 tar czf - --exclude .venv --exclude .git \
  --exclude ./data/raw --exclude ./data/interim --exclude ./data/processed \
  --exclude ./data/snapshots --exclude ./data/historic --exclude ./data/backup \
  --exclude ./web/node_modules --exclude ./web/.next \
  --exclude ./web-v2/node_modules --exclude ./web-v2/.next --exclude ./local \
  --exclude '__pycache__' --exclude '*.egg-info' . |
  kubectl exec -i "$POD" -c collector -- sh -c \
    "mkdir -p /data/app $SHARED && cat > /tmp/code.tgz && gzip -t /tmp/code.tgz &&
     rm -rf /data/app/web /data/app/web-v2 $SHARED/web $SHARED/web-v2 &&
     tar xzf /tmp/code.tgz -C /data/app &&
     tar xzf /tmp/code.tgz -C $SHARED && rm /tmp/code.tgz"

kubectl rollout restart deployment/mietcheck-collector
kubectl rollout status deployment/mietcheck-collector --timeout=600s
if kubectl get deployment mietcheck-web >/dev/null 2>&1; then
  kubectl rollout restart deployment/mietcheck-web  # rebuilds the app from the new code
fi

# The container installs dependencies before starting; wait until the CLI is usable.
for _ in $(seq 1 60); do
  if kubectl exec deploy/mietcheck-collector -c collector -- \
      sh -c 'test /data/venv/.installed -nt /data/app/pyproject.toml' 2>/dev/null; then
    echo "venv ready"
    exit 0
  fi
  sleep 10
done
echo "venv not ready after 10 minutes" >&2
exit 1
