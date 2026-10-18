.PHONY: install lint test probe deploy sync status process validate app labels
PY := .venv/bin

install:
	python3.11 -m venv .venv && $(PY)/pip install -e ".[dev]"

lint:
	$(PY)/ruff check src tests scripts && $(PY)/ruff format --check src tests scripts && $(PY)/mypy src/mietcheck

test:
	$(PY)/pytest --cov=mietcheck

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

validate:          ## compare the engine with the official online query
	$(PY)/mietcheck validate-engine --n 24

app:               ## interactive web app (http://localhost:8501)
	$(PY)/streamlit run app/Home.py

labels:            ## labelling / spot-check tool
	$(PY)/streamlit run app/labeling.py
