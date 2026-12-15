# BHT cluster deployment

Namespace `ggyv9412`, kube context `oidc_ds_cluster`. Requires the BHT VPN (FortiClient).

## Resources

| Object | File | Purpose |
|---|---|---|
| PVC `mietcheck-data` (20 Gi, `cephcsi`, RWO) | `k8s/pvc.yml` | code (`/data/app`), venv (`/data/venv`), SQLite DB + `status.json` |
| PVC `mietcheck-backup` (120 Gi, `shared`/CephFS, RWX) | `k8s/pvc.yml` | hourly DB backups (72 kept), historic DB backup, processed results, LLM requests/answers, model cache; separate storage backend |
| Deployment `mietcheck-collector` | `k8s/collector-deployment.yml` | `mietcheck collect`, one replica, CPU node (`gpu=false`) |
| Pod `mietcheck-sync` | `k8s/sync-pod.yml` | read backups without touching the collector |
| Pod `mietcheck-probe` | `k8s/probe-pod.yml` | one-off source probes from the cluster IP |

No image registry is needed: the pod runs stock `python:3.11-slim`, code is copied onto the
data volume, and dependencies are installed into a venv on the volume when `pyproject.toml`
changes.

## Robustness

- `strategy: Recreate` + one replica → never two SQLite writers.
- Kubernetes restarts the container on crash or node loss; state is on the PVC.
- Liveness probe: `status.json` must be younger than 10 min (main loop rewrites it every minute).
- Each portal runs in its own thread; an exception in one cycle is logged and retried after 60 s.
- `status.json` sets `alert_no_new_listings: true` (and logs `alert.no_new_listings`) when no new
  listing arrived in 6 h.
- Gaps are visible afterwards from the `runs` table (one row per crawl/detail run).

## Automation (runs without the laptop)

| When (UTC) | Object | What |
|---|---|---|
| continuously | Deployment `mietcheck-collector` | live collection (15 min cadence per portal) + Wayback backfill; DB backup to the shared volume every hour (72 kept) |
| every 3 h at :20 (00:20, 03:20, … UTC) | CronJob `mietcheck-nightly` (CPU) | newest DB backup → LLM request export → full processing → `/backup/processed/listings.parquet` + `nightly_summary.json` |
| every 3 h at :40 | CronJob `mietcheck-llm-nightly` (GPU) | answers new LLM requests (resumable, quick when nothing is new) |
| every 3 h, 70 min after the LLM run (01:50, 04:50, … UTC) | CronJob `mietcheck-nightly-merge` (CPU) | same processing again, so the LLM answers are in the data right away |
| every 3 h, 20 min after the merge (02:10, 05:10, … UTC) | CronJob `mietcheck-analysis` (CPU, full Python image) | `mietcheck analyse`: model + SHAP, asking rents then/now, time on market → `/backup/processed/*.json` |

Hourly DB backups mean every run starts from data at most one hour old; the processed data is at most ~3 h behind the collector.

The nightly jobs run from `/backup/app` (code copied there by `scripts/deploy_code.sh`) and
keep their own venv in `/backup/venv`. Results reach the laptop with `make sync`
(`scripts/sync_from_cluster.sh`), whenever it is online with VPN.

```bash
make sync                                                     # pull newest results
kubectl create job nightly-manual --from=cronjob/mietcheck-nightly   # run now
kubectl get cronjobs; kubectl get jobs -l app=mietcheck
```

## Common commands

```bash
# first-time setup
kubectl apply -f k8s/pvc.yml
kubectl apply -f k8s/collector-deployment.yml
scripts/deploy_code.sh                       # copies code, restarts, waits for rollout

# update code
scripts/deploy_code.sh

# logs / status
kubectl logs deployment/mietcheck-collector -f
kubectl exec deploy/mietcheck-collector -- cat /data/app/data/raw/status.json
kubectl exec deploy/mietcheck-collector -- /data/venv/bin/mietcheck status

# restart / stop / start
kubectl rollout restart deployment/mietcheck-collector
kubectl scale deployment/mietcheck-collector --replicas=0
kubectl scale deployment/mietcheck-collector --replicas=1

# copy data to the laptop (consistent online backup, collector keeps running)
scripts/pull_data.sh                         # -> data/snapshots/mietcheck-<UTC>.db

# backups
kubectl apply -f k8s/sync-pod.yml
kubectl exec mietcheck-sync -- ls -l /backup
kubectl cp mietcheck-sync:/backup/<file>.db data/snapshots/<file>.db
kubectl delete pod mietcheck-sync
```

## Probing from the cluster

```bash
kubectl apply -f k8s/probe-pod.yml
kubectl wait --for=condition=Ready pod/mietcheck-probe
COPYFILE_DISABLE=1 tar czf - --exclude .venv --exclude .git --exclude data . |
  kubectl exec -i mietcheck-probe -- sh -c 'mkdir -p /app && tar xzf - -C /app'
kubectl exec mietcheck-probe -- sh -c 'cd /app && pip install -q -e . && python scripts/probe_sources.py --label cluster'
kubectl delete pod mietcheck-probe
```

2026-10-17: cluster egress IP 141.64.3.221 (BHT). Probe results identical to the home IP.

## LLM extraction (GPU batch job)

Open model on the BHT GPUs, no external API: Qwen2.5-14B-Instruct-AWQ served by vLLM with
guided JSON decoding (`scripts/llm_batch.py`, `k8s/llm-extract-job.yml`). The job reads and
writes `/backup/llm` on the CephFS backup volume (ReadWriteMany), so it can run on any GPU
node while the collector holds the data volume. The model cache lives in `/backup/hf-cache`.

```bash
# 1. requests for listings without an answer (runs in the collector pod)
kubectl exec deploy/mietcheck-collector -c collector -- sh -c \
  'cd /data/app && /data/venv/bin/mietcheck llm export'
# 2. run the batch job (resumable: finished answers are skipped on restart)
kubectl delete job mietcheck-llm-extract --ignore-not-found
kubectl apply -f k8s/llm-extract-job.yml
kubectl logs -f job/mietcheck-llm-extract
# 3. copy answers to the laptop and use them in the pipeline
kubectl apply -f k8s/sync-pod.yml && kubectl wait --for=condition=Ready pod/mietcheck-sync
mkdir -p data/interim/llm && kubectl cp mietcheck-sync:/backup/llm/answers.jsonl data/interim/llm/answers.jsonl
mietcheck process --llm-answers data/interim/llm
```

## Collection gaps

`analysis/coverage.py` reads the collector's run log: a gap is a stretch of more than three
cycles (45 min) in which a portal started no search run. Every processing run writes
`processed/collection.json`; the overview page shows it under *Datenqualität*.

| period | result |
|---|---|
| 17 Oct 2026 15:51 – 20 Oct 2026 11:13 UTC | no gap on any active portal (deploy restarts interrupt for about a minute) |

## The app on the cluster

`k8s/web-deployment.yml`: Deployment `mietcheck-web` (FastAPI + Next.js) on the processed data of
the shared volume, always current without syncing. Open it with `make cluster-app` (VPN; a
port-forward to http://localhost:3000 and, for version 2, http://localhost:3001). `scripts/deploy_code.sh` restarts it so it rebuilds from
the new code (about 3 minutes).

## Copying results to the Mac

`make sync` (VPN) copies the newest results into the project's `data/` folder. It is run by
hand – regularly during the semester and once more at the data freeze before the presentation.

## GPU rule

The BHT cluster only allows A100, V100, P100 and K80 GPUs. All GPU manifests (`llm-extract-job.yml`,
`llm-nightly-cronjob.yml`, `silver-label-job.yml`) therefore select `gpu In ["a100"]`
(V100/P100/K80 are too old for the vLLM version; the A100 80 GB runs Qwen2.5-14B and 72B AWQ).
