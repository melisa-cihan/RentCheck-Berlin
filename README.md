# RentCheck Berlin

How far do Berlin asking rents exceed the legal maximum? RentCheck collects every new rental
listing from the major portals, places each flat in the **Berliner Mietspiegel 2026**, computes
the limit of the **Mietpreisbremse** (§§ 556d ff. BGB) with honest uncertainty, and shows the
result on a map, per listing and as a rent check for your own flat.

![Overview](docs/img/overview.png)

## Problem, customer, urban-tech relevance

Since 2015, new leases in Berlin may not exceed the local comparative rent by more than 10 %.
The rule is only enforced when a tenant complains – and nobody has an overview of how often it
is broken. The customer is the city (Senatsverwaltung, Bezirke) and tenant advice services: they
need to know where, for which flats and by how much asking rents exceed the limit. RentCheck turns
the law and the city's open data (Mietspiegel, Wohnlage register, LOR boundaries) into code and
applies it to the live rental market.

## Key findings (data as of 20 Oct 2026)

| | |
|---|---|
| Listings collected | 7,627 (7,244 flats after cross-portal deduplication), since 17 Oct 2026 |
| Regular flats with an assessment | 1,194 (unfurnished, not temporary, with net cold rent) |
| **Likely over the Mietpreisbremse** (P ≥ 90 %) | **72 %**; 848 flats over even in the landlord's best case |
| Median asking rent / comparative rent | 1.41× (median 409 € per month above the limit) |
| Furnished flats | 93 % likely over, median 1.79× – the furniture loophole |
| State-owned landlords (inberlinwohnen) | 29 % likely over vs 74 % commercial, 73 % private |
| Asking rents ImmoScout, median per m² | 8.93 € (2015) → 20.09 € (2026), +125 %, every district > +100 % |
| Mietspiegel 2024 → 2026, same flats | comparative rent +8.2 % (7.91 → 8.28 €/m²) – asking rents are 2.4× the comparative rent |
| What drives the overshoot (spatial CV, SHAP) | first occupancy, construction year, centrality, fitted kitchen |

"Likely over" is not "illegal": exemptions such as the previous rent or a comprehensive
modernisation are invisible in listings (see [legal & ethics](docs/legal_ethics.md)).

## Architecture

```mermaid
flowchart LR
    subgraph Cluster["BHT Kubernetes cluster"]
        P1[ImmoScout24<br/>mobile API] --> C
        P2[Kleinanzeigen] --> C
        P3[inberlinwohnen] --> C
        W[Wayback Machine<br/>2011-2016] --> H[(historic DB)]
        C[collector<br/>15-min cadence] --> DB[(SQLite)]
        DB -- hourly backup --> B[(backup volume)]
        B --> N[processing every 3 h]
        N --> L[LLM extraction<br/>Qwen2.5-14B on GPU]
        L --> N
    end
    subgraph Pipeline["mietcheck package"]
        N --> NORM[normalise + dedup]
        NORM --> GEO[geocoding<br/>Wohnlage register]
        GEO --> ENG[Mietspiegel engine<br/>strict interval + Monte Carlo]
        ENG --> CLS[classification]
        CLS --> AN[analysis<br/>map stats, ML + SHAP, history]
    end
    REF[Mietspiegel 2026 PDF<br/>Wohnlage WFS, LOR] --> GEO
    REF --> ENG
    AN --> API[FastAPI] --> WEB[Next.js app]
    AN --> ST[Streamlit app]
```

Layers (`src/mietcheck/`): `collector` (one adapter per portal behind `PortalAdapter`) →
`storage` (repository over SQLite) → `domain` (pure business logic, no I/O: Mietspiegel engine,
Orientierungshilfe, legal rules, probabilistic estimate) → `processing` / `analysis` → `api`
and `app` (presentation only). Extractors (`FeatureExtractor`: regex, LLM) and the geocoder are
swappable; the Mietspiegel edition is configuration.

## Data sources

| Source | Access | Licence / terms | Coverage |
|---|---|---|---|
| ImmoScout24 | public mobile-app endpoints (route learned from Fredy) | portal terms; research use, no redistribution | live since 17 Oct 2026 |
| Kleinanzeigen | HTML (JSON-LD) | portal terms; research use | live since 17 Oct 2026 |
| inberlinwohnen.de (state-owned companies) | HTML / Livewire JSON | portal terms | live since 17 Oct 2026 |
| Wayback Machine (ImmoScout search pages) | CDX API + snapshots | Internet Archive terms | 2011–2016, ~18,000 captures |
| Berliner Mietspiegel 2026 + Orientierungshilfe | PDF from mietspiegel.berlin.de | official publication | 189 table cells |
| Wohnlage 2026 address register | WFS gdi.berlin.de | Geoportal Berlin, dl-de/zero-2-0 | 400,505 addresses |
| Bezirke, Ortsteile | WFS gdi.berlin.de | Geoportal Berlin, dl-de/zero-2-0 | current boundaries |
| LOR 2021 (Planungsräume, Bezirksregionen) | WFS gdi.berlin.de | CC BY 3.0 DE, Amt für Statistik Berlin-Brandenburg | current boundaries |

Blocked or unusable sources (WG-Gesucht, Immowelt beyond page 1, archived exposés) and probe
results: [docs/data_sources.md](docs/data_sources.md).

## Method in brief

1. **Collection** every 15 minutes per portal, each detail page once, personal data removed in
   the adapters; hourly database backups to a second volume ([cluster](docs/cluster.md)).
2. **Normalisation and deduplication** across portals (complete linkage on PLZ, street, area,
   rooms, price; same-portal listings online at the same time stay separate).
3. **Location** via the official Wohnlage register with precision levels address › coordinates ›
   street › PLZ › Ortsteil; Ost/West after the old district borders, as the Mietspiegel requires.
4. **Text features** by Qwen2.5-14B (guided JSON, six prompt parts) merged over a regex baseline;
   micro-F1 0.83 vs 0.55 for regex on 300 reviewed listings ([evaluation](docs/extraction_eval.md)).
5. **Mietspiegel engine** with the Orientierungshilfe (five groups, ±20 % of the half-span),
   validated against the official online query: 24/24 cells identical ([validation](docs/validation.md)).
6. **Uncertainty**: a strict interval (every unknown at its extreme → proof) and a Monte-Carlo
   estimate with priors from the listings (→ realistic probability of exceeding the limit).
7. **Analysis**: shares by district, LOR region, portal, landlord and category; hedonic model
   with spatial cross-validation and SHAP; asking rents 2011–2016 vs today.

Details and limitations: [docs/methodology.md](docs/methodology.md). What each page of the
website shows and how to read it: [docs/website_guide.md](docs/website_guide.md). Every decision explained
with the alternatives we rejected (incl. why LightGBM): [docs/project_report.md](docs/project_report.md).

| | | |
|---|---|---|
| ![Map](docs/img/map.png) | ![Rent check](docs/img/mietcheck.png) | ![Explorer](docs/img/explorer.png) |

## Setup and reproduction

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,app,api,ml]"        # macOS: brew install libomp (for LightGBM)
cp .env.example .env                      # optional contact address for the User-Agent
cd web && npm install && cd ..            # web front end (Node 20)

make probe       # check every data source
make cluster-app # the app running on the cluster, live data -> http://localhost:3000 and :3001 (VPN)
make sync        # copy the newest cluster results into data/ (VPN)
make api         # FastAPI on http://localhost:8000 (OpenAPI docs: /docs)
make web         # Next.js app on http://localhost:3000
make app         # Streamlit fallback on http://localhost:8501
make test lint   # tests (coverage ≥ 80 %, domain 100 %), ruff, mypy
```

Everything heavy runs on the BHT Kubernetes cluster: collection (Deployment), processing, LLM
extraction (GPU) and the analysis reports (model + SHAP, rent history, time on market) as
CronJobs every 3 hours; `make sync` only copies the finished results. `make process` and
`make analyse` exist for reproducing a step locally from a snapshot. Deployment, logs,
restarts and copying data out: [docs/cluster.md](docs/cluster.md). To collect on a home machine instead:
`mietcheck collect` (long-running loop) or `mietcheck crawl --portal immoscout --details 20`.

CI (GitHub Actions) runs lint, type checks, tests and the web build on every push.

## Limitations, legal and ethical notes

Asking rents are not contract rents; exemptions are not observable; expensive flats may stay
online longer; the Orientierungshilfe is not part of the qualified Mietspiegel. Only public
pages are collected, without circumventing bot protection and without storing personal data.
**Not legal advice** – tenants should contact the Berliner Mieterverein or a district tenant
advice service. Full discussion: [docs/legal_ethics.md](docs/legal_ethics.md).

## Future work / thesis directions

- Longitudinal analysis over months: time on market and price cuts of overpriced flats.
- Mietspiegel editions 2017–2023 (PDFs downloaded; 2024 and 2026 are parsed) for a longer series.
- The introduction of the Mietpreisbremse in June 2015 is inside the historic data (before/after).
- Other cities with a qualified Mietspiegel (Munich, Hamburg) – the edition is configuration.
- Causal effect of Milieuschutz areas; better placement within the span with ML; link to a
  future Berlin Mietkataster.

## Credits

- Portal access patterns (ImmoScout24 mobile API endpoints, Livewire structure of
  inberlinwohnen.de) were learned from [Fredy](https://github.com/orangecoding/fredy) by
  Christian Kellner (Apache-2.0 with Commons Clause and attribution clause). No Fredy code is
  included; this project reimplements the access in Python.
- Geodata: Geoportal Berlin / Wohnlagen 2026, ALKIS Bezirke and Ortsteile (dl-de/zero-2-0);
  LOR 2021 © Amt für Statistik Berlin-Brandenburg (CC BY 3.0 DE). Licences as stated in the WFS
  capabilities (checked 20 Oct 2026). Mietspiegel: Senatsverwaltung für Stadtentwicklung, Bauen
  und Wohnen Berlin.
- Historic pages: Internet Archive, Wayback Machine.
- LLMs: Qwen2.5-14B-Instruct (Apache-2.0) for extraction and Qwen2.5-72B-Instruct (Qwen licence)
  for the silver-standard labels, served with vLLM on the BHT GPU cluster.
