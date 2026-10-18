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

```bash
pip install -e ".[app]"
make sync      # newest data from the cluster (VPN)
make process   # rebuild data/processed/listings.parquet
make app       # http://localhost:8501
```

Pages: overview, map (LOR Bezirksregionen), *Mietcheck* (legal maximum for your own flat),
explorer, insights, methodology.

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
