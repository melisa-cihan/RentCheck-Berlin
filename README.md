# RentCheck Berlin

How often do Berlin asking rents break the rent brake? RentCheck collects rental listings from the
major portals, places every flat in the official **Berliner Mietspiegel 2026**, computes the legal
maximum of the **Mietpreisbremse** (§§ 556d ff. BGB) with its uncertainty, and shows the result as
a rent check for your own flat, on a map and per listing.

![Start page](docs/img/home.png)

## The problem

Since 2015, the rent for a new lease in Berlin may not exceed the local comparative rent by more
than 10 %. The rule is only enforced when a tenant complains, and nobody has an overview of how
often it is broken. Tenants rarely know their legal maximum, and the city and tenant advice
services cannot see where, for which flats and by how much asking rents exceed it.

RentCheck turns the law and the city's open data (Mietspiegel, Wohnlage register, LOR boundaries)
into code and applies it to the live rental market:

- **Tenants and flat seekers** check one flat: maximum rent for the exact address, and how certain
  the result is when details are missing.
- **The city, districts and tenant advice services** see the market: shares over the limit by
  district, landlord type and flat category, and every listing with its assessment.

## Results

Listings first seen between **17 October and 16 December 2026**.

| | |
|---|---|
| Listings collected | 39,347 from three portals, 30,522 distinct flats after cross-portal deduplication |
| Regular flats with an assessment | 5,566 (unfurnished, permanent, with year built; new builds from 2014 are exempt) |
| **Likely over the limit** (P ≥ 90 %) | **57 %** (95 % interval 55–58 %); 2,991 flats (54 %) are over even in the landlord's best case |
| Typical overshoot | median rent 1.21× the comparative rent (1.1× allowed); €282 per month above the limit for the median flat that is likely over it |
| Furnished and temporary flats | 87 % likely over (furnished), 69 % (temporary only): the furniture loophole |
| Landlord type | state-owned 14 %, commercial 65 %, private 70 % likely over |
| Districts | from 26 % (Marzahn-Hellersdorf) to 67 % (Charlottenburg-Wilmersdorf) |
| Asking rents since 2015 | ImmoScout24 median €8.94/m² (2015) → €18.74/m² (2026), +110 %; every district +85 % or more |
| Mietspiegel 2024 → 2026 | +7.4 % for the same flats (€7.16 → €7.82/m²) |
| What drives the overshoot | condition (first occupancy), year built, fitted kitchen, landlord type, distance to the centre |
| Time on market | ImmoScout24: median 9.8 days for flats likely over the limit vs 1.9 days for compliant ones (log-rank test: p < 0.001) |

"Likely over the limit" is not "illegal": exemptions such as a higher previous rent or a
comprehensive modernisation are not visible in a listing ([legal and ethical notes](docs/legal_ethics.md)).
The model, time-on-market and asking-rent results use listings up to 23 December 2026. The website
shows all listings up to that date, so its figures differ slightly from this table.

| | |
|---|---|
| ![Rent check](docs/img/rent-check.png) | ![Map](docs/img/map.png) |
| **Rent check:** legal maximum for one flat, with the range when features are unknown | **Map:** share over the limit by district or district region (LOR) |

## Methodology

1. **Collection.** Three portals (ImmoScout24, Kleinanzeigen and inberlinwohnen.de, the portal of
   the state-owned housing companies) every 15 minutes, each detail page fetched once. Personal
   data is removed before anything is stored. Archived ImmoScout24 search pages from 2011–2016
   (Wayback Machine) give the historic comparison.
2. **Cleaning and deduplication.** One schema for all portals; the same flat listed on several
   portals is merged by complete-linkage clustering on postcode, street, floor, area, rooms and
   rent.
3. **Location.** Every address is matched to the official Wohnlage register (400,505 addresses),
   with fallbacks to coordinates, street, postcode and Ortsteil; East/West after the historic
   border, as the Mietspiegel requires.
4. **Features from the listing text.** The legal rent depends on about 90 features (fitted kitchen,
   parquet, lift, …) that are mostly only mentioned in the free text. Qwen2.5-14B-Instruct reads
   them (guided JSON, six prompt parts) on top of a regex baseline: micro-F1 **0.83 vs 0.55** for
   regex alone, on 300 listings with reviewed labels ([evaluation](docs/extraction_eval.md)).
5. **Law as code.** The Mietspiegel 2026 table (189 cells) and the Orientierungshilfe as pure
   Python functions, validated against the city's official online query: **24 of 24 cells
   identical** ([validation](docs/validation.md)).
6. **Uncertainty.** A listing mentions only a few features, so the legal maximum is a range. A
   strict interval sets every unknown feature to its extreme (over the limit even in the
   landlord's best case is a proof); a Monte Carlo simulation draws unknown features from their
   observed frequencies and gives the **probability of exceeding the limit**.
7. **Analysis.**
   - Shares by district, LOR region, portal, landlord type, flat size and category.
   - **Drivers of the overshoot:** LightGBM predicts the ratio asking rent / comparative rent;
     tested with **spatial cross-validation** (whole districts held out) against a mean baseline
     and a ridge regression. R² **0.41** vs 0.32 (ridge) on 5,771 flats; a random split would
     report 0.50, because neighbouring flats leak into the test data. **SHAP** values show which
     features drive the predictions and in which direction.
   - **Time on market:** Kaplan–Meier survival curves, with listings that are still online as
     censored observations. Reported for ImmoScout24 only: Kleinanzeigen shows just the newest
     result pages, so listings drop out of sight there after four to five days.
   - **Rents over time:** asking rents 2011–2016 vs today on the same portal, and the change from
     Mietspiegel 2024 to 2026 for the same flats.

Every decision with the alternatives that were rejected: [docs/project_report.md](docs/project_report.md).
Details and limitations: [docs/methodology.md](docs/methodology.md). How far the results can be
trusted: [docs/robustness.md](docs/robustness.md). How to read each page of the
website: [docs/website_guide.md](docs/website_guide.md).

![Insights](docs/img/insights.png)

## Architecture

```mermaid
flowchart LR
    subgraph Cluster["BHT Kubernetes cluster"]
        P1[ImmoScout24] --> C
        P2[Kleinanzeigen] --> C
        P3[inberlinwohnen] --> C
        W[Wayback Machine<br/>2011–2016] --> H[(historic DB)]
        C[collector<br/>every 15 min] --> DB[(SQLite)]
        DB -- hourly backup --> B[(backup volume)]
        B --> N[processing<br/>every 3 h]
        N <--> L[LLM extraction<br/>Qwen2.5-14B, vLLM]
    end
    subgraph Package["mietcheck Python package"]
        N --> NORM[normalise +<br/>deduplicate]
        NORM --> GEO[geocoding<br/>Wohnlage register]
        GEO --> ENG[Mietspiegel engine<br/>interval + Monte Carlo]
        ENG --> AN[analysis<br/>statistics, LightGBM + SHAP,<br/>survival, history]
    end
    REF[Mietspiegel PDF<br/>Geoportal WFS] --> GEO
    REF --> ENG
    AN --> API[FastAPI] --> WEB[Next.js web app]
```

The package (`src/mietcheck/`) is layered: `collector` (one adapter per portal) → `storage`
(SQLite repository) → `domain` (pure business logic without I/O: Mietspiegel, Orientierungshilfe,
legal rules, probabilistic estimate) → `processing` / `analysis` → `api`. Extractors (regex, LLM)
and the geocoder are swappable, and the Mietspiegel edition is configuration.

| Part | Technology |
|---|---|
| Collection and processing | Python 3.11, httpx, selectolax, pydantic, pandas, SQLite |
| Geodata | geopandas, shapely, WFS services of the Geoportal Berlin |
| Text extraction | Qwen2.5-14B-Instruct (AWQ) served with vLLM; regex baseline |
| Statistics and ML | numpy, scipy, scikit-learn, LightGBM, SHAP, Kaplan–Meier |
| Backend | FastAPI (OpenAPI docs at `/docs`) |
| Front end | Next.js 14, React, TypeScript, Tailwind CSS, MapLibre GL, Motion |
| Infrastructure | Kubernetes (Deployments and CronJobs), GitHub Actions |
| Quality | pytest (coverage ≥ 80 %, domain layer 100 %), ruff, mypy, pre-commit |

## Data sources

| Source | Access | Licence / terms | Coverage |
|---|---|---|---|
| ImmoScout24 | public mobile-app endpoints | portal terms; research use, no redistribution | 17 Oct 2026 on |
| Kleinanzeigen | HTML with JSON-LD | portal terms; research use, no redistribution | 17 Oct 2026 on |
| inberlinwohnen.de | HTML / Livewire JSON | portal terms; research use, no redistribution | 17 Oct 2026 on |
| Wayback Machine (ImmoScout24 search pages) | CDX API and snapshots | Internet Archive terms | 2011–2016 |
| Berliner Mietspiegel 2026 and 2024, Orientierungshilfe | PDF, mietspiegel.berlin.de | official publication | 189 table cells |
| Wohnlage 2026 address register | WFS, gdi.berlin.de | dl-de/zero-2-0 | 400,505 addresses |
| Bezirke, Ortsteile | WFS, gdi.berlin.de | dl-de/zero-2-0 | current boundaries |
| LOR 2021 (Planungsräume, Bezirksregionen) | WFS, gdi.berlin.de | CC BY 3.0 DE, Amt für Statistik Berlin-Brandenburg | current boundaries |

**The collected listings are not part of this repository** and cannot be redistributed. The
repository contains code, the official reference tables and, for the extraction evaluation, the
labels of 300 listings (portal, listing ID and yes/no features, without text). Blocked or unusable
sources and probe results: [docs/data_sources.md](docs/data_sources.md).

## Run it

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,app,api,ml]"   # macOS: LightGBM needs libomp (brew install libomp)
cp .env.example .env                 # contact address for the scraper's User-Agent

make probe     # check that every data source is reachable
make api       # FastAPI on http://localhost:8000
make web2      # web app on http://localhost:3001 (first time: cd web-v2 && npm install)
make test lint # tests, ruff, mypy
```

The web app needs processed data in `data/processed/`. To build it yourself: collect with
`mietcheck collect` (long-running) or `mietcheck crawl --portal immoscout --details 20`, then
`make process` and `make analyse`. On the BHT cluster, collection, processing and the analyses run
as Kubernetes workloads and `make sync` copies the results ([docs/cluster.md](docs/cluster.md)).
`web/` is the first version of the front end (`make web`, port 3000).

The LLM extraction ran on the cluster's GPUs until 17 December 2026. Listings collected after that
only have regex features, so the main results above are limited to listings first seen before
17 December.

## Limitations

- Asking rents are offers, not contract rents.
- Exemptions (previous rent, comprehensive modernisation) cannot be seen in a listing, so the
  results say "likely over the limit", never "illegal".
- Expensive flats may stay online longer and are over-represented in a snapshot; new listings per
  day and the time-on-market analysis account for this.
- The Orientierungshilfe, used to place a flat within the Mietspiegel range, is not part of the
  qualified Mietspiegel.
- For about 2,700 regular flats the year built is given neither as a field nor in the text, so they
  cannot be assessed.

Only public pages are collected, without logging in and without circumventing bot protection.
**Not legal advice:** tenants should contact the Berliner Mieterverein or a district tenant advice
service. Full discussion: [docs/legal_ethics.md](docs/legal_ethics.md).

## Next steps

- χ² test / logistic regression for the landlord and district differences.
- Error analysis of the overshoot model by flat type.
- Estimate the missing years built to assess more flats (first step in
  [docs/robustness.md](docs/robustness.md)).
- The start of the Mietpreisbremse in June 2015 lies inside the historic data (before/after).
- Other cities with a qualified Mietspiegel (Munich, Hamburg): the edition is configuration.

## Credits

- Portal access patterns (ImmoScout24 mobile API endpoints, Livewire structure of
  inberlinwohnen.de) were learned from [Fredy](https://github.com/orangecoding/fredy) by
  Christian Kellner (Apache-2.0 with Commons Clause and attribution clause). No Fredy code is
  included; the access is reimplemented in Python.
- Geodata: Geoportal Berlin / Wohnlagen 2026, ALKIS Bezirke and Ortsteile (dl-de/zero-2-0);
  LOR 2021 © Amt für Statistik Berlin-Brandenburg (CC BY 3.0 DE). Mietspiegel: Senatsverwaltung
  für Stadtentwicklung, Bauen und Wohnen Berlin.
- Historic pages: Internet Archive, Wayback Machine.
- Language models: Qwen2.5-14B-Instruct (Apache-2.0) for extraction and Qwen2.5-72B-Instruct
  (Qwen licence) for the reference labels, served with vLLM on the BHT GPU cluster.

Master's project by Melisa Cihan, Berliner Hochschule für Technik (BHT), course Urban Technologies,
winter semester 2026/27.
