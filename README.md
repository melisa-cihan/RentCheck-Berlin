# Mietspiegel-Check Berlin

Monitoring tool that checks advertised Berlin rents against the legal maximum under the
*Mietpreisbremse* (§§ 556d ff. BGB), based on the Berliner Mietspiegel 2026.

> Work in progress. See `mietspiegel_project_prompt.md` for scope and `docs/data_sources.md` for source status.

## Setup

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
```

## Probing data sources

```bash
make probe
```

## App

Two front ends on the same numbers (`src/mietcheck/analysis/views.py`, `analysis/rent_check.py`):

**Web app (Next.js + FastAPI)**, the main interface:

```bash
pip install -e ".[app,api]"
cd web && npm install && cd ..
make sync      # newest data from the cluster (VPN)
make process   # rebuild data/processed/listings.parquet
make api       # FastAPI on http://localhost:8000 (docs: /docs)
make web       # Next.js on http://localhost:3000
```

**Streamlit** (backup, no Node needed): `make app` → http://localhost:8501

Pages: overview, map (Bezirke / LOR Bezirksregionen), *Mietcheck* (legal maximum for your own
flat), explorer, insights, methodology. The explorer keeps every column reachable without
horizontal scrolling: pinned key columns plus one topic group at a time, a card view, and a
detail panel with all values, the features read from the text and the other listings of the
same flat. Filters live in the URL; the filtered table downloads as CSV.

## Collection

```bash
mietcheck crawl --portal immoscout --max-pages 2 --details 5   # one-off local run
mietcheck collect                                             # long-running loop
mietcheck status
```

Production collection runs on the BHT Kubernetes cluster, see `docs/cluster.md`.

## Credits

- Portal access patterns (ImmoScout24 mobile API endpoints, Livewire structure of
  inberlinwohnen.de) were learned from [Fredy](https://github.com/orangecoding/fredy) by
  Christian Kellner (Apache-2.0 with Commons Clause and attribution clause). No Fredy code is
  included; this project reimplements the access in Python.
