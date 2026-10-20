.PHONY: install lint test probe deploy sync status process analyse validate app api web cluster-app labels
PY := .venv/bin
# Cluster results synced by `make sync` / the daily LaunchAgent; the apps read them from here.
SYNC_DIR ?= $(HOME)/MietCheck-data
ifneq ($(wildcard $(SYNC_DIR)/processed/listings.parquet),)
export MIETCHECK_DATA_PROCESSED := $(SYNC_DIR)/processed
endif

install:
	python3.11 -m venv .venv && $(PY)/pip install -e ".[dev,app,api,ml]"

lint:
	$(PY)/ruff check src tests scripts && $(PY)/ruff format --check src tests scripts && $(PY)/mypy src/mietcheck

test:
	$(PY)/pytest --cov=mietcheck --cov-report=term

probe:
	$(PY)/python scripts/probe_sources.py --label local

deploy:            ## copy code to the cluster and restart the collector
	scripts/deploy_code.sh

sync:              ## pull newest cluster results to this machine
	scripts/sync_from_cluster.sh

status:
	kubectl exec deploy/mietcheck-collector -c collector -- /data/venv/bin/mietcheck status

process:           ## rebuild data/processed/listings.parquet locally from the newest snapshot
	$(PY)/mietcheck process --llm-answers data/interim/llm

analyse:           ## model + SHAP, rent history, time on market (normally done by the cluster)
	$(PY)/mietcheck analyse

validate:          ## compare the engine with the official online query
	$(PY)/mietcheck validate-engine --n 24

app:               ## interactive web app (http://localhost:8501)
	$(PY)/streamlit run app/Home.py

api:               ## JSON API for the web front end (http://localhost:8000/docs)
	$(PY)/uvicorn mietcheck.api.app:app --reload --port 8000

web:               ## Next.js front end (http://localhost:3000), needs `make api`
	cd web && npm run dev

cluster-app:       ## the app running on the cluster, live data: http://localhost:3000 (VPN)
	kubectl port-forward service/mietcheck-web 3000:3000

labels:            ## labelling / spot-check tool
	$(PY)/streamlit run app/labeling.py
