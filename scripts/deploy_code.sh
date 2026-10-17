#!/usr/bin/env bash
# Copy the current code into the running collector pod and restart it.
# Usage: scripts/deploy_code.sh
set -euo pipefail
cd "$(dirname "$0")/.."

POD=$(kubectl get pod -l app=mietcheck,role=collector -o jsonpath='{.items[0].metadata.name}')
echo "Syncing code into ${POD}:/data/app"
COPYFILE_DISABLE=1 tar czf - --exclude .venv --exclude .git --exclude data \
  --exclude '__pycache__' --exclude '*.egg-info' . |
  kubectl exec -i "$POD" -- sh -c 'mkdir -p /data/app && tar xzf - -C /data/app'
kubectl rollout restart deployment/mietcheck-collector
kubectl rollout status deployment/mietcheck-collector --timeout=600s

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
