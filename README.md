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
