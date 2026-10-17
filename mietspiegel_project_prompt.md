# Project Brief for Claude Code: "MietCheck Berlin" – Rent-Regulation Compliance Monitor

> Paste this whole file into Claude Code (or save it as `PROJECT_BRIEF.md` in an empty repo and tell Claude Code: "Read PROJECT_BRIEF.md and execute it phase by phase").

---

## 0. Your role and how to work

You are my engineering partner for a university data-science project. Build the complete project end to end: data collection (scraping + APIs), cleaning, geodata processing, a legal-rent calculation engine, analysis/ML, an interactive web UI, tests, and documentation.

Working rules:
1. **Work in phases** (see §7). At the end of each phase: run the code, show me a short summary of what works, what's broken, and numbers (rows collected, match rates, test results). Then continue.
2. **Never invent data.** Mietspiegel values, legal thresholds, URLs and API endpoints must come from official sources you actually fetched or that I provide. If a source is unreachable, stop and tell me; don't hard-code guesses. Mark anything unverified with `# TODO VERIFY`.
3. **Verify every external source first** with a small probe script (`scripts/probe_*.py`) before building on it. Record the result in `docs/data_sources.md`.
4. **Be a polite scraper**: throttle, cache, respect robots.txt where feasible, identify a contact in the User-Agent if appropriate, never store personal data (landlord names, phone numbers, emails).
5. **Everything reproducible**: config in `config.yaml`, secrets in `.env` (never committed), raw data archived, deterministic pipeline steps, `make`/CLI commands for each step.
6. Prefer Python 3.11+. Use `uv` or `pip` + `requirements.txt`. Type hints, docstrings, `pytest` tests, `ruff` formatting. **Clean code and clean architecture are graded – follow §9 strictly.**
7. Ask me only when a decision is genuinely mine (e.g. paying for an LLM API, running a scraper on my home machine). Otherwise make the sensible choice and note it in `docs/decisions.md`.

---

## 1. Course context (why this project exists)

- Course: **"Applications 2: Urban Technologies"**, Master, Berliner Hochschule für Technik (BHT), winter semester 2026/27.
- Format: end-to-end data-science project; final **15-min presentation + 5-min discussion**, graded on presentation, artefacts (code, slides) and discussion. Presentations are around mid/late January 2027.
- **Grading criteria** (optimise for all four):
  1. **Task difficulty** – own data acquisition (scraping/APIs) scores far higher than Kaggle. Copying a Kaggle kernel or "AI slop" is explicitly penalised.
  2. **Solution complexity** – appropriate trade-off between algorithmic complexity and quality of the result.
  3. **Usefulness of the outcome** – a real customer could use it.
  4. **Structure and quality of the presentation** – slides, or a live demo of a web app / notebook walkthrough.
- The lecturer plays the "customer" (e.g. a city representative). The course stresses the data-science life cycle: understand problem → understand data → clean → model → visualise → (deploy).
- Previous projects (avoid duplicating them, but we can learn from them): bike routing Berlin (OSM + infravelo), BVG delay scraping (bvg-rest, Kubernetes), German foreclosure auction ranking (ZVG scraping + LLM template extraction + XGBoost rent model), flat-location rater (Fredy + BVG + H3 hexes, Flask/React), green roofs Milan, urban walkability (OSMnx).
- I may continue this into a **Master thesis**, so the architecture should be extensible (longitudinal tracking, more cities, better models).

---

## 2. The problem and the customer

**Customer framing:** Berlin's Senate Department for Urban Development, Building and Housing (SenStadt) / district housing offices / tenant associations (Berliner Mieterverein). They lack a systematic, automated view of how far **advertised** rents exceed what is **legally allowed** under the *Mietpreisbremse*. Berlin is debating a digital *Mietkataster* (rent register); this project is a working prototype of such a monitoring tool built on public data.

**Core question:** For each rental listing currently advertised in Berlin, what is the maximum legal rent under the Mietpreisbremse (based on the Berliner Mietspiegel 2026), and by how much does the asking rent exceed it? Where, for which flat types, on which portals, and for which landlord types is overpricing concentrated?

**Urban-tech angle (state this explicitly in README and slides):** civic tech for rent-regulation enforcement; geospatial (address-level Wohnlage, district/LOR/H3 aggregation); built on city open data; addresses urban affordability and displacement.

**Secondary module (if time permits):** "Rent vs. buy" – given legal rent and purchase listings + current mortgage rates, years until buying beats renting, per district.

---

## 3. Domain knowledge you need (verify each against official texts)

### 3.1 Berliner Mietspiegel 2026
- Published 28 May 2026 by SenStadt, qualified Mietspiegel (§ 558d BGB), replaces Mietspiegel 2024. Average local comparative rent 7.71 €/m² (2024: 7.21). The table has 189 rent fields (2024: 163). Official site: **https://mietspiegel.berlin.de/** (PDF brochure, table, "Orientierungshilfe zur Spanneneinordnung", street directory with Wohnlage, online Abfrageservice). Also published in the Amtsblatt für Berlin.
- Structure (verify in the PDF): table cells indexed by **Baualtersklasse/Bezugsfertigkeit** (construction period), **Wohnfläche** class, **Wohnlage** (einfach / mittel / gut), sometimes equipment (e.g. heating/bath). Each cell gives a **lower value, mean value (Mittelwert) and upper value** of the *Nettokaltmiete* in €/m²/month.
- **Spanneneinordnung**: the Orientierungshilfe has feature groups (typically: bathroom, kitchen, flat, building, residential environment) with positive and negative features; each group's net balance moves the rent within the span (commonly ±20% of the distance between mean and upper/lower bound per group). **Implement exactly what the 2026 brochure says**, not this summary.
- Scope limits: applies to non-price-bound flats in multi-family buildings; excludes e.g. social housing, single/two-family houses, certain flats (check list in brochure). Flats outside scope → flag "not assessable".
- Wohnlage per address: official street directory + address-level geodata. Historic editions are published as WFS on the Berlin geoportal with URLs like `https://gdi.berlin.de/services/wfs/wohnlagenadr2015` (also 2005, 2007, 2009…). **Find the 2026 (or latest) layer** via the GDI Berlin catalogue (https://gdi.berlin.de/geonetwork/) or FIS-Broker; if 2026 isn't available as WFS, parse the street directory from the Amtsblatt/PDF and document it.

### 3.2 Mietpreisbremse (§§ 556d ff. BGB)
- For new leases in designated tight markets, rent may be at most **10% above the local comparative rent** (ortsübliche Vergleichsmiete). Federally extended until **31 Dec 2029** (Bundestag decision June 2025). **Verify that Berlin's current state regulation (Mietenbegrenzungsverordnung) is in force and covers all of Berlin** and note its validity dates.
- Key exceptions (each must become a flag/feature, since they create uncertainty):
  - New buildings first used/rented after **1 Oct 2014** → exempt.
  - First letting after **comprehensive modernisation** → exempt.
  - **Previous rent (Vormiete)** higher than the cap may be kept → unknown to us; treat as uncertainty.
  - Simple modernisation surcharges allowed.
  - **Furnished flats**: furniture surcharge is legal but must be reasonable; a common loophole. **Temporary/short leases** (Wohnen auf Zeit) are another known loophole. Track both as separate categories.
  - Applies to **Nettokaltmiete** (cold rent excluding utilities); listings often show Warmmiete or unclear values → parse carefully.
- Further legal thresholds (for a severity scale; verify current wording): § 5 WiStG *Mietpreisüberhöhung* (>20% above comparative rent, with conditions), § 291 StGB *Mietwucher* (>50%).

### 3.3 Severity classes (proposal – refine)
| Class | Asking rent vs. local comparative rent (OVM) |
|---|---|
| compliant | ≤ 110% of OVM |
| likely Mietpreisbremse breach | > 110% |
| possible Mietpreisüberhöhung | > 120% |
| possible Mietwucher | > 150% |
| not assessable | outside scope, exempt (new build ≥ 2014), or insufficient data |

### 3.4 Uncertainty is the main methodological contribution
Listings rarely contain all Mietspiegel features. **Do not impute a single value silently.** Compute the legal maximum as an **interval** [min legal rent, max legal rent] by running the Spanneneinordnung under the most landlord-friendly and most tenant-friendly assumptions for unknown features. Then classify each listing as:
- **definitely over** (asking > max of interval × 1.10),
- **possibly over** (between),
- **definitely compliant** (asking ≤ min of interval × 1.10).
Report results with these confidence tiers. Optionally add a probabilistic version (feature priors from the data, Monte Carlo).

---

## 4. Data sources (probe each one first)

### 4.1 Rental listings (own scraped data – the core)
- **Fredy** (https://github.com/orangecoding/fredy), source-available real-estate watcher, actively maintained, 29 portals incl. **ImmoScout24 (via reverse-engineered mobile API), Immowelt, Kleinanzeigen, WG-Gesucht**; Docker image `ghcr.io/orangecoding/fredy:master`; stores listings in SQLite; deduplicates across portals; has geocoding. Its docs note **VPS/datacenter IPs get blocked** and mention residential proxies → **run collection on my BHT cluster CPU pods (see §7.1), probe first whether the university IP is blocked, and keep my home machine as fallback.** Note its licence (Apache-2.0 + Commons Clause + attribution) – credit it.
- Strategy:
  1. Run Fredy with one Berlin "rent apartment" search per portal, sorted by date, interval ~15–30 min. This gives new listings continuously at low request volume.
  2. Write our own **detail fetcher** (`collector/details.py`) that reads new listing URLs from Fredy's SQLite DB and fetches each detail page **once** (Playwright or httpx, throttled, randomised delays, retries with backoff, caching raw HTML to `data/raw/html/` compressed). Detail pages contain construction year, equipment, floor, heating, furnished flag, Kaltmiete vs Warmmiete, description text.
  3. Alternatively/additionally write portal-specific scrapers if Fredy's fields are insufficient. Keep a per-portal adapter interface.
- **Control group – state-owned landlords**: check **https://www.inberlinwohnen.de/** (bundles listings of Berlin's six municipal housing companies: degewo, Gewobag, HOWOGE, GESOBAU, Stadt und Land, WBM). If scrapable, collect it; public landlords should comply → validates our method and enables a private-vs-public comparison. Mark flats requiring a WBS.
- Store **listing snapshots over time** (first seen, last seen, price changes) → time-on-market and price-cut analysis; important for the thesis continuation.
- Fields to keep: portal, listing_id, url, first_seen, last_seen, title, description (text, for extraction), address (street, number if given, PLZ, district), lat/lon if given, Kaltmiete, Nebenkosten, Warmmiete, area m², rooms, floor, construction year, condition, equipment fields, furnished, temporary lease, WBS required, energy certificate, landlord type (private/agent/company – infer from portal fields, no personal names).

### 4.2 Mietspiegel 2026
- https://mietspiegel.berlin.de/ – download the PDF/table; parse into `data/reference/mietspiegel_2026.csv` (cell id, Baualtersklasse, area class, Wohnlage, lower, mean, upper, conditions). Parse the Orientierungshilfe into a structured YAML (`data/reference/spanneneinordnung_2026.yaml`). **Hand-check every cell against the PDF** with a test that compares counts (189 fields) and spot values.
- Validation: pick ~20 diverse example flats, compute with our engine, compare with the **official online Abfrageservice** result; document deviations.
- Also parse Mietspiegel 2024 for comparison (rent increase per cell between editions = nice chart).

### 4.3 Geodata
- **Wohnlage layer** (WFS, see §3.1).
- **Address geocoding**: prefer Berlin's official address dataset (ALKIS/“Adressen Berlin” WFS via GDI Berlin – verify) for exact matching; fall back to **Nominatim** (max 1 req/s, cache results) or Photon. Many listings only give street or PLZ → keep a `geo_precision` column (address / street / PLZ / district).
- **Boundaries**: districts (Bezirke), LOR planning areas (Planungsräume) from Berlin open data / ODIS (https://daten.odis-berlin.de/), postcodes (https://daten.odis-berlin.de/de/dataset/plz/).
- Optional context layers (for analysis/thesis): **Monitoring Soziale Stadtentwicklung** (social index per LOR), Milieuschutz areas (soziale Erhaltungsgebiete), noise map (Umweltatlas), population density.

### 4.4 Finance module (optional)
- Mortgage rates: **Deutsche Bundesbank SDMX REST API** `https://api.statistiken.bundesbank.de/rest/data/{flowRef}/{key}` – free, no key. Series e.g. `BBIM1.M.DE.B.A2C.A.R.A.2250.EUR.N` (effective interest rate, new business, housing loans to households) and fixed-rate-period variants.
- Purchase prices: scraped sale listings (same pipeline) + official transaction data from the **Gutachterausschuss** (Kauffälle layers on GDI Berlin, licence dl-de/zero-2.0; check latest year) for calibration.

### 4.5 Benchmarks for validation/discussion
- Berliner Mieterverein reports (2026) that ~90% of contracts it checked were overpriced, especially flats < 40 m² and in Mitte / Friedrichshain-Kreuzberg. Compare our findings (note selection bias: their sample is tenants who sought help; ours is listings).
- BBSR / IBB Wohnungsmarktbericht for asking-rent levels.

---

## 5. Methods

1. **Cleaning & dedup**: normalise prices (Kalt vs Warm), area, rooms; detect duplicates across portals (area ± 1 m², rooms, geo proximity, price) – reuse Fredy's dedup where possible; remove WG rooms, commercial units, parking spaces, swaps (Tauschwohnung), and holiday rentals unless modelled separately.
2. **Feature extraction from text**: 
   - Baseline: regex/rules for construction year, floor, "Einbauküche", "Balkon", "Aufzug", "Parkett", "möbliert", "befristet", heating type, bath features, etc.
   - Main: **LLM template filling** with a Pydantic schema mirroring the Mietspiegel features (like the previous foreclosure project but feeding a legal calculation). Use constrained JSON output. Options: local model via Ollama (e.g. Llama 3.1 8B / Mistral-NeMo / Qwen) for zero cost, or Claude API if I approve the cost. Each feature value must be `true / false / unknown` – **"unknown" is a first-class value**.
   - **Evaluation**: I will hand-label ~100–150 listings (build a tiny labelling tool or a CSV template). Report per-feature precision/recall for regex vs LLM. This is a key slide.
3. **Mietspiegel engine** (`mietcheck/engine.py`): pure, unit-tested function `legal_rent(features) -> {cell, lower, mean, upper, ovm_min, ovm_max, cap_min, cap_max, in_scope, exemptions}`. 100% test coverage on the engine; property tests (monotonicity: adding a positive feature never lowers the result).
4. **Classification** with the interval logic of §3.4.
5. **Analysis**:
   - Share of definitely/possibly overpriced listings by district, LOR, H3 hex (resolution 8), area class, construction period, portal, landlord type, furnished vs unfurnished, temporary vs permanent, public vs private landlord.
   - Average overshoot in €/month and €/year per flat; extrapolated "excess rent" per district (clearly labelled as an estimate with assumptions).
   - Time dynamics: new listings per day, time-on-market vs overshoot (do overpriced flats stay online longer?), price cuts.
   - **Hedonic / ML model** (e.g. gradient boosting with SHAP) predicting overshoot ratio from features + location context (social index, Milieuschutz, distance to centre/transit). Use spatial cross-validation (group by district or spatial blocks) to avoid leakage. Compare with a simple linear baseline – justify the complexity trade-off.
   - Optional: spatial autocorrelation (Moran's I, hotspot Getis-Ord Gi*) of overshoot.
6. **Finance module** (optional): break-even years buy vs rent per district using legal rent vs asking rent, purchase price per m², Bundesbank rate, closing costs (Grunderwerbsteuer Berlin 6.0% – verify, notary/land registry, agent fee), maintenance, opportunity cost of equity. Show sensitivity to interest rate.

---

## 6. Interactive UI (deliverable for the live demo)

Build a polished, interactive web app. Recommended stack: **Streamlit** (fast) with **pydeck** or **folium/leaflet** maps; alternative if time allows: FastAPI backend + MapLibre/React frontend. Pick Streamlit first, make it look professional (custom theme, German/English toggle).

Pages:
1. **Overview dashboard**: KPIs (listings collected, % definitely/possibly overpriced, median overshoot €/month), time series of collection, data-quality panel (geo precision, feature coverage).
2. **Map**: H3 hex / district / LOR choropleth of overpricing share and median overshoot; toggles for confidence tier, flat size, furnished, landlord type; click a hex → listing table (no personal data).
3. **"Check my rent" calculator**: user enters address (geocoded → Wohnlage), size, construction year, features via checkboxes → shows Mietspiegel cell, span, legal maximum under Mietpreisbremse, and how their rent compares; disclaimer "not legal advice, contact Mieterverein".
4. **Explorer**: filter/sort listings, show each listing's computed interval and which assumptions drove uncertainty.
5. **Insights**: charts for the key findings (portal comparison, furnished loophole, public vs private, size effect, Mietspiegel 2024 → 2026 changes, model SHAP).
6. **Methods & limitations** page (short).
7. (Optional) **Rent vs buy** page.

Also provide: a static export (HTML/PNG charts) for slides, and a short demo script for the presentation.

---

## 7. Phases and timeline (today: 17 Oct 2026; presentation ≈ mid/late Jan 2027)

| Phase | Weeks | Output |
|---|---|---|
| P0 Setup & source probing | 1 | repo, config, probe scripts, `docs/data_sources.md` with status of every source |
| P1 **Start collection ASAP on the BHT cluster** | 1 (then runs continuously) | collector deployed on my BHT Kubernetes CPU pods (see §7.1), health check + daily row-count log, alert if 0 new rows in 6 h, backups |
| P2 Reference data | 1–2 | parsed Mietspiegel 2026 (+2024), Spanneneinordnung YAML, Wohnlage layer, boundaries; tests vs PDF |
| P3 Engine | 2 | `legal_rent()` + tests + validation vs official Abfrageservice |
| P4 Cleaning, geocoding, extraction | 3–4 | clean dataset, geocoding with precision levels, regex + LLM extraction, labelling set + evaluation |
| P5 Classification & analysis | 5–7 | interval classification, aggregations, ML model, notebooks with findings |
| P6 UI | 6–9 | Streamlit app with all pages |
| P7 Finance module (optional) | 8–9 | rent-vs-buy page |
| P8 Freeze & presentation | 10–12 | data freeze date, final numbers, slides outline, demo script, README polish |

Collection must start in week 1 so I have ~3 months of data. Make collection robust (lesson from a previous project on the same kind of cluster that lost 10 days of data when its CPU nodes were shut down): auto-restart, logging, monitoring, nightly backup of the DB to a second location.

### 7.1 Collection on the BHT Kubernetes cluster
- Deploy the collector to my **BHT cluster CPU pods** so it runs constantly, independent of my laptop. Provide in `k8s/`: a `Dockerfile` for the collector, a `Deployment` (or `CronJob` for scheduled polling, e.g. every 15–30 min for new listings), a **PersistentVolumeClaim** for the SQLite/DuckDB store and raw HTML, `Secret`/`ConfigMap` for config, resource requests/limits sized for CPU pods, and liveness/readiness probes.
- Add a small **status endpoint or status file** (last successful run per portal, rows today, errors) and a script I can run (`kubectl exec`/`kubectl cp`) to pull data snapshots and logs down for local development.
- Nightly backup job: copy the DB from the PVC to a second location (e.g. a second PVC or download to my machine via a documented command).
- Document in `docs/cluster.md`: how to build/push the image, `kubectl apply` steps, how to check logs, how to restart, how to copy data out. Ask me for cluster-specific details (namespace, registry, storage class) instead of guessing.
- **Risk: portals may block the university IP range** the way they block datacenter IPs. Probe each portal from the cluster first. If a portal is blocked from the cluster, document it and keep a fallback: the same container runs on my home machine via `docker compose` with an identical configuration.

### 7.2 Develop everything else on dummy data in parallel
Real data will accumulate on the cluster over weeks; **do not wait for it**. While collection runs:
- Build a **synthetic data generator** (`src/mietcheck/dummy/`) that produces realistic fake listings with the same schema as the real collector output: plausible Berlin addresses/coordinates spread across districts, area/rooms/construction-year distributions, Kalt/Warmmiete, equipment flags, furnished/temporary shares, portal and landlord type, realistic German description texts (with deliberately missing or ambiguous features), duplicates across portals, and first/last-seen timestamps. Make it seedable and configurable (number of listings, share overpriced).
- Use dummy data to build and test **everything downstream**: cleaning, geocoding interfaces, extraction (regex + LLM on dummy texts), the engine, classification, analysis, ML pipeline, the full Streamlit UI and the notebooks.
- Switching from dummy to real data must be **a single config flag** (`data_source: dummy | real`), not code changes. The UI shows a visible "DEMO DATA" banner while running on dummy data.
- Whenever a real snapshot is pulled from the cluster, re-run the pipeline on it, fix schema mismatches, and replace dummy-based findings with real ones. Final numbers, charts and slides must come **only from real data**; dummy data is never presented as results.

---

## 8. Known problems and how to handle them

| Problem | Mitigation |
|---|---|
| Portals block scraping (403/429, CAPTCHA), esp. from cloud/university IPs | probe from the BHT cluster first, fall back to home IP per portal if blocked, low frequency, only new listings, Fredy's ImmoScout mobile-API path, backoff; never solve CAPTCHAs automatically; if a portal blocks persistently, drop it and document |
| Terms of service forbid scraping; GDPR | research-only, minimal data, no personal data, no redistribution of raw listings, aggregate results only in public outputs; legal/ethics slide |
| Site structure changes | adapter per portal, schema validation, alert on parse-failure rate > X% |
| Address missing or only PLZ | geo_precision column; Wohnlage becomes uncertain → widen interval (min/max over Wohnlagen in that area) |
| Kaltmiete vs Warmmiete unclear | parsing rules + LLM; exclude if unresolved; report share |
| Construction year missing | infer range from text ("Altbau", "Neubau", "Erstbezug") → multiple possible cells → interval |
| New builds (≥ Oct 2014) exempt | flag "Erstbezug/Neubau"; classify as not assessable unless clearly older |
| Vormiete / modernisation exemptions unknown | cannot be observed → state clearly; "definitely over" means "over unless an exemption applies" |
| Furnished/temporary flats | separate category, analyse as loophole, don't mix into main stats |
| Duplicates across portals and reposts | cross-portal dedup + reposting detection |
| Selection bias (listings ≠ all leases; expensive flats stay online longer) | discuss; analyse by first-seen cohort; compare with Mieterverein / Mietspiegel |
| LLM hallucinates features | constrained schema, "unknown" default, evaluation on labelled set, regex cross-check |
| Mietspiegel 2026 Wohnlage geodata not available as WFS | parse street directory; fall back to 2024 layer + document |
| Cluster nodes shut down / pod evicted (a previous BHT project lost 10 days this way) | restart policy, liveness probes, PVC storage, nightly backups, alert on 0 new rows in 6 h; gap log shown in UI (histogram of entries per day) |
| Real data arrives slowly while development continues | build everything on the synthetic generator (§7.2), one config flag to switch to real data, "DEMO DATA" banner |
| Large data / memory | DuckDB/Parquet instead of giant CSVs; compress raw HTML |

---

## 9. Code quality and architecture (graded as an artefact – treat as non-negotiable)

The code will be reviewed by the lecturer, so it must look like professional software, not a pile of notebooks.

**Architecture**
- **Layered, modular design** with clear boundaries: `collector` (I/O with portals) → `storage` (repository layer over DuckDB/SQLite) → `domain` (pure business logic: Mietspiegel engine, legal rules, classification) → `analysis` → `app` (presentation only). The domain layer has **no I/O and no framework imports**, so it is fully unit-testable.
- **Ports & adapters for portals**: an abstract `PortalAdapter` interface (`search()`, `fetch_detail()`, `parse()`); one class per portal. Adding a portal = adding one file. Same pattern for geocoders (`Geocoder` interface with BerlinAddressGeocoder, NominatimGeocoder) and extractors (`FeatureExtractor` with RegexExtractor, LLMExtractor).
- **Typed domain models** with Pydantic: `Listing`, `ListingFeatures`, `MietspiegelCell`, `LegalRentResult`, `Classification`. Validate data at every boundary.
- **Configuration over constants**: legal thresholds, Mietspiegel edition, throttling, URLs in `config.yaml`, loaded via a typed settings object (pydantic-settings). Mietspiegel edition is pluggable (2024, 2026, future) → important for the thesis.
- **Pipeline as composable, idempotent steps** with a CLI (Typer): `mietcheck probe | crawl | monitor | reference | process | classify | analyse | app`. Each step reads from and writes to the store, so it can be re-run independently.
- Dependency injection (pass adapters/repos into services) instead of globals; no hidden state.

**Clean code**
- SOLID, small single-purpose functions, meaningful names, no duplicated logic, no magic numbers (named constants or config), early returns, no commented-out code.
- Full **type hints**, checked with `mypy --strict` on `domain/` (at least); docstrings on public functions (Google style).
- **Structured logging** (`logging`/`structlog`) instead of prints; custom exception types (`PortalBlockedError`, `ParseError`, `OutOfScopeError`) with handling at the right layer.
- Tooling: `ruff` (lint + format), `mypy`, `pytest` + `pytest-cov`, `pre-commit` hooks. Target ≥ 80% coverage overall, 100% on the engine and legal rules.
- Tests: unit tests (engine, parsers on saved HTML fixtures, classification), property-based tests (`hypothesis`) for engine monotonicity, an integration test of the whole pipeline on a small fixture dataset. No live network calls in tests.
- **Notebooks only for exploration and presenting findings**; they import from the package and contain no business logic.
- GitHub Actions CI: lint, type check, tests on every push.
- Meaningful git history: small commits with conventional messages (`feat:`, `fix:`, `test:`, `docs:`).

## 10. Repository structure

```
mietcheck-berlin/
├── README.md
├── PROJECT_BRIEF.md
├── config.yaml
├── .env.example
├── pyproject.toml / requirements.txt
├── Makefile                # make probe | collect | reference | process | analyse | app | test
├── docker-compose.yml      # fredy + collector + (optional) app; home-machine fallback
├── k8s/                    # Dockerfile, Deployment/CronJob, PVC, ConfigMap/Secret, backup job for the BHT cluster
├── .github/workflows/ci.yml
├── .pre-commit-config.yaml
├── src/mietcheck/
│   ├── cli.py              # Typer CLI entry point
│   ├── settings.py         # typed config
│   ├── collector/          # PortalAdapter interface + one adapter per portal, crawl & monitor jobs, fredy bridge
│   ├── storage/            # repository layer (DuckDB/SQLite), schemas, migrations
│   ├── geo/                # Geocoder interface + implementations, Wohnlage & boundary joins
│   ├── extraction/         # FeatureExtractor interface, regex + LLM extractors, evaluation
│   ├── domain/             # PURE logic: models, mietspiegel engine, legal rules, classification
│   ├── analysis/           # aggregations, ML model, spatial stats
│   ├── dummy/              # seedable synthetic listing generator (same schema as real data)
│   └── finance/            # optional rent-vs-buy module
├── app/                    # streamlit app (pages/), presentation only
├── scripts/                # probe_*.py, backups, labelling tool
├── notebooks/              # EDA, evaluation, findings (clean, numbered, executed)
├── data/
│   ├── raw/                # gitignored
│   ├── interim/            # gitignored
│   ├── processed/          # gitignored (parquet/duckdb)
│   └── reference/          # mietspiegel csv/yaml, small boundary files (committed if licence allows)
├── tests/
└── docs/
    ├── data_sources.md     # every source, URL, licence, probe date, status
    ├── cluster.md          # BHT cluster deployment, logs, restarts, copying data out
    ├── decisions.md
    ├── legal_ethics.md
    ├── methodology.md
    └── presentation_outline.md
```

---

## 11. README requirements

The README must contain:
1. Title, one-paragraph pitch, screenshot/GIF of the app.
2. Problem, customer, urban-tech relevance.
3. Key findings (filled in at the end, with numbers and confidence tiers).
4. Architecture diagram (Mermaid) of the full workflow: portals → Fredy/collector → raw store → cleaning → geocoding + Wohnlage → LLM extraction → Mietspiegel engine → interval classification → analysis/ML → app.
5. Data sources table (source, access method, licence, coverage period).
6. Method summary incl. the interval/uncertainty approach and the extraction evaluation.
7. Setup & reproduction (step-by-step commands, home-machine collection instructions, env vars).
8. Limitations, legal & ethical notes, disclaimer (not legal advice).
9. Future work / thesis directions: longitudinal analysis across Mietspiegel editions, other cities with qualified Mietspiegel (Munich, Hamburg), causal effect of Milieuschutz, better ML placement within spans, integration with a Mietkataster.
10. Credits (Fredy licence attribution, Berlin open data licences "Geoportal Berlin / [dataset]", Bundesbank, OSM).

---

## 12. Presentation support (final phase)

Create `docs/presentation_outline.md` with a 15-minute storyline:
1. Hook: a real (anonymised) listing and its legal maximum.
2. Problem & customer; why it's urban tech.
3. Data acquisition pipeline (show the difficulty: scraping, blocking, geodata, PDF parsing).
4. The Mietspiegel engine + uncertainty intervals (the methodological core).
5. Extraction evaluation (regex vs LLM).
6. Findings: map, portals, size, furnished loophole, public vs private.
7. ML model + SHAP (what drives overpricing).
8. Live demo: "Check my rent" + map.
9. Limitations & ethics.
10. Next steps / thesis.
Also prepare likely discussion questions with answers (selection bias, legality of scraping, exemptions, why intervals, why not Kaggle).

---

## 13. Definition of done

- Collection ran continuously on the BHT cluster for ≥ 8 weeks with documented gaps.
- ≥ several thousand unique Berlin rental listings (report the real number).
- Engine validated against the official Abfrageservice on ≥ 20 cases.
- Extraction evaluated on ≥ 100 hand-labelled listings.
- All tests pass; `make all` reproduces processed data and figures from raw data.
- Interactive app runs locally with one command and is demo-ready, on real data.
- README, methodology, data sources, legal/ethics docs complete.

**Start now with Phase 0: set up the repo and write probe scripts for every source in §4. Report the probe results before moving on. Then prioritise getting the collector running on the BHT cluster, and build the rest on dummy data while it collects.**
