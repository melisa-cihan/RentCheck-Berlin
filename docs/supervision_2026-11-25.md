# MietCheck Berlin – supervision briefing (25 Nov 2026)

Melisa Cihan · Applications 2: Urban Technologies · BHT

Numbers: data as of 19 Nov 2026 (collection running since 17 Oct 2026). All results are
preliminary until the data freeze in early January 2027.

---

## 1. The problem in one paragraph

Since 2015 Berlin has had the **Mietpreisbremse** (§§ 556d ff. BGB): the rent of a new lease may
exceed the *local comparative rent* (ortsübliche Vergleichsmiete) by at most **10 %**. The
comparative rent comes from the official **Berliner Mietspiegel**, a table of rent ranges by
construction year, flat size and residential area quality (Wohnlage), plus ~90 features
(kitchen, bathroom, floor, …) that move a flat up or down inside the range.

The law is only enforced **when a tenant complains**. Nobody – not the city, not tenant advice
services – knows how often it is broken, where, for which flats and by how much.

**MietCheck** collects all new rental listings in Berlin, computes the legal maximum rent for
each flat and measures how far the asking rent is above it.

**Customer:** the city (Senatsverwaltung für Stadtentwicklung, Wohnungsaufsicht of the
Bezirke) and tenant advice services (Mieterverein). Secondary: tenants themselves.

---

## 2. Pipeline – from scraping to results

```
portals ──► collector (Kubernetes, every 15 min) ──► SQLite ──► hourly backup
                                                                    │
            every 3 h: normalise ► deduplicate ► geocode ► LLM feature extraction
                       ► Mietspiegel engine ► uncertainty ► classification ► analysis
                                                                    │
                                              FastAPI ──► Next.js web app
```

### Step 1 – Data acquisition (own scraping)

| Source | Content | Access | Library |
|---|---|---|---|
| ImmoScout24 | largest portal | public endpoints of the mobile app (JSON) | `httpx` |
| Kleinanzeigen | many private landlords | HTML pages with embedded JSON-LD | `httpx`, `selectolax` |
| inberlinwohnen.de | the six state-owned housing companies | HTML / Livewire JSON | `httpx`, `selectolax` |
| Wayback Machine | archived ImmoScout search pages 2011–2016 | CDX API + snapshots | `httpx`, `selectolax` |
| Berliner Mietspiegel 2026 and 2024 | official rent table + Orientierungshilfe | PDF parsing | `pdfplumber` |
| Geoportal Berlin | Wohnlage of 400,505 addresses; Bezirke, Ortsteile, LOR regions | WFS geodata services | `httpx`, `geopandas` |

- Runs as a **Kubernetes Deployment** on the BHT cluster since **17 Oct 2026**, one worker per
  portal, a new search every 15 minutes, each detail page fetched once.
- Hourly database backups (72 kept), a liveness probe restarts the collector if it hangs.
- **Coverage 99.7 %** of the time; the only gap is a cluster-wide outage on 4 Nov (2.5 h).
- Ethics: public pages only, no login, no circumvention of bot protection (WG-Gesucht and
  Immowelt block → dropped and documented), polite rate, **no personal data stored**
  (removed inside the adapters). Legal basis: text and data mining for research (§§ 44b, 60d UrhG).

### Step 2 – Normalisation and deduplication
- Unified schema for all portals (`pydantic` models), prices and areas parsed and checked.
- The same flat is often listed on several portals: **complete-linkage clustering** on PLZ,
  street, area, rooms and price. 26,436 listings → **25,687 distinct flats**.

### Step 3 – Location (geocoding)
- Each address is matched to the official Wohnlage register (400,505 addresses) with fallback
  levels: address › coordinates › street › PLZ › Ortsteil (`geopandas`, `shapely`, spatial joins).
- East/West Berlin by the historic border – the Mietspiegel requires it for old buildings.
- **79 %** of regular flats are located at exact address level.

### Step 4 – Feature extraction from the listing text (LLM)
- The Mietspiegel needs features that are only in the free text (fitted kitchen, parquet,
  balcony, modernised bathroom, …).
- **Qwen2.5-14B-Instruct** (4-bit), served with **vLLM** on one **A100 GPU** of the cluster,
  guided JSON output, six prompt parts; merged over a **regex baseline**.
- Evaluated against **300 manually reviewed listings** (reference drafted by Qwen2.5-72B, then
  174 corrections by hand), 46 features.

### Step 5 – Mietspiegel engine ("law as code")
- The 2026 table (189 cells) and the Orientierungshilfe (five feature groups, each ±20 % of the
  half-span) implemented as pure Python functions.
- **Validated against the official online query of the city: 24/24 cells identical.**

### Step 6 – Uncertainty
A listing mentions 0–15 of the ~90 features, so the comparative rent is not a single number:
- **Strict interval:** every unknown feature set to its extreme. If a flat is over the cap even
  in the landlord's best case, that is a proof → `definitely_over`.
- **Monte-Carlo estimate:** unknown features drawn from their observed frequencies (priors from
  the listings) → **probability of exceeding the cap** `p_over_cap` (`numpy`, `scipy`).
- Classes: *likely over* (P ≥ 90 %), *uncertain*, *likely compliant* (P ≤ 10 %).

### Step 7 – Analysis
- Shares by Bezirk, LOR Bezirksregion, portal, landlord type, category (`pandas`).
- **Hedonic model:** LightGBM predicts the ratio asking rent / comparative rent;
  **spatial cross-validation** (GroupKFold by Bezirk) against a mean baseline and RidgeCV;
  **SHAP** values explain which features drive the overshoot (`lightgbm`, `scikit-learn`).
- **Time on market:** Kaplan–Meier survival curves (offline after 12 h without being seen;
  right-censored if still online).
- **History:** Wayback listings 2011–2016 vs today (same portal, like-for-like); Mietspiegel
  2024 → 2026 for the same flats.

### Step 8 – Presentation
- **FastAPI** REST API (OpenAPI docs) → **Next.js 14 / React / Tailwind** web app with
  **MapLibre GL** maps; **Streamlit** as fallback.
- App, collector, processing (every 3 h), LLM job (GPU, every 3 h) and analyses all run on the
  cluster as Deployments and CronJobs.

### Software engineering
Python 3.11 package with layered architecture (collector → storage → domain → processing/analysis
→ api/app; the domain layer is pure logic without I/O), `pytest` (coverage 84 %, domain 100 %),
`ruff`, `mypy`, pre-commit, GitHub Actions CI (Python + web build).

---

## 3. Data and target – answers to the professor's questions

### What is the target variable?
**ratio = asking net cold rent ÷ local comparative rent (Mietspiegel)**

- 1.0 = exactly the comparative rent; **> 1.10 = above the Mietpreisbremse cap**.
- Used in three forms:
  1. continuous ratio (regression model),
  2. probability `p_over_cap` (Monte Carlo),
  3. three classes: likely over / uncertain / likely compliant.

### Is the target clean?

| Part | Quality | Why |
|---|---|---|
| Numerator: asking net cold rent | **clean** | present for 100 % of regular flats; 137 listings without it are excluded |
| Denominator: comparative rent | **estimated, with known uncertainty** | most features are unknown → interval; median width of the strict interval 0.8 ratio points → that is why we report a probability |
| Location | good | 79 % exact address; rest PLZ level → Wohnlage uncertain, propagated in Monte Carlo |
| Outliers | filtered | typos in listings (e.g. wrong area) give absurd ratios; the model keeps 0.3 ≤ ratio ≤ 4 |
| Ground truth "illegal" | **does not exist** | no court decisions per flat → we validate the engine (24/24) and the extraction (F1) instead, and say "likely over", never "illegal" |

### Do we have the data we need? – the funnel

| Step | Listings |
|---|---|
| All collected listings | 26,436 (25,687 distinct flats) |
| Excluded: flat swaps 6,576 · WBS required (regulated rent) 1,840 · rooms in shared flats 599 · no rent / no area 158 | −9,173 |
| Furnished or temporary (separate analysis, "loophole") | 6,420 |
| **Regular flats** | **10,843** |
| not assessable: new builds from 2014 (exempt by law) | −3,544 |
| not assessable: construction year unknown | −2,634 |
| **Regular flats with a target** | **4,665** |

Portals: ImmoScout 13,102 · Kleinanzeigen 11,344 · inberlinwohnen 1,960.

**What we do not have (limitations):**
- Contract rents – only **asking rents** (offers, not leases).
- Legal exemptions are invisible: previous rent (Vormiete), comprehensive modernisation.
- Selection bias: expensive flats may stay online longer → over-represented in a snapshot
  (we use new listings per day and time on market to handle this).

**Possible improvement:** recover the construction year for the 2,634 flats from the text (LLM)
or from building data → up to +56 % assessable flats.

### Is the task complex enough? (not "merging tables + one line of pandas")
1. Own data acquisition from three portals, continuously for months, on Kubernetes, plus
   140,000 historic listings from the Wayback Machine.
2. Cross-portal entity resolution (deduplication by clustering).
3. Geocoding against 400,505 official addresses with fallback levels and spatial joins.
4. LLM information extraction from free text with a proper evaluation (precision/recall/F1).
5. Law as code: Mietspiegel + Orientierungshilfe, validated against the official tool.
6. Uncertainty propagation: strict interval + Monte-Carlo simulation.
7. ML with **spatial** cross-validation (random CV would leak: R² 0.43 vs honest 0.32) and SHAP.
8. Survival analysis with censoring (Kaplan–Meier).

---

## 4. Research questions

**Main question:** *How often, where and why do Berlin asking rents exceed the legal maximum of
the Mietpreisbremse – and does the market react to it?*

| # | Question | Result type | Status | Current answer (preliminary) |
|---|---|---|---|---|
| RQ1 | **How often?** Share of regular flats above the cap, and by how much in €/month | share + CI, median € | ✅ share, ⏳ CI | 2,489 of 4,665 (**53 %**) likely over, 1,202 uncertain; 63 % of the decided cases |
| RQ2 | **Where?** Which Bezirke / LOR regions have the highest overshoot? | map + test | ✅ map, ⏳ χ² test | map by 12 Bezirke and 143 Bezirksregionen |
| RQ3 | **Who and what?** Furnished vs unfurnished, first occupancy, landlord type | shares + **p-value** | ✅ shares, ⏳ test | furnished 93 % over; state-owned 29 % vs commercial 74 % (data of 20 Oct) |
| RQ4 | **Why?** Which features explain the overshoot beyond the Mietspiegel? | R², MAE, SHAP | ✅ | LightGBM R² 0.32 (spatial CV) vs 0.19 linear; drivers: first occupancy, construction year, centrality, fitted kitchen |
| RQ5 | **Does the market punish it?** Do overpriced flats stay online longer? | survival curves + **log-rank p-value** | ✅ curves, ⏳ test | median 5.6 vs 1.6 days (data of 4 Nov) – too early, needs more weeks |
| RQ6 | **Over time:** gap between asking rents and the Mietspiegel since 2015 | time series, growth rates | ✅ | ImmoScout median 8.93 €/m² (2015) → 20.09 €/m² (2026), +125 %; Mietspiegel 2024 → 2026 only +8.2 % |
| M1 | **Method:** can an LLM reliably extract the legally relevant features? | precision, recall (sensitivity), F1 | ✅ | micro-F1 **0.83** LLM vs **0.55** regex; precision 0.80, recall 0.86 |
| M2 | **Method:** is the Mietspiegel engine correct? | agreement | ✅ | 24/24 cells identical with the official online query |

✅ done · ⏳ planned

Hypotheses for the tests:
- H3: P(over cap) is lower for state-owned than for commercial landlords (χ² test / logistic
  regression with controls for Bezirk and size).
- H5: flats likely over the cap stay online longer than compliant flats (log-rank test).
  If they do **not**, demand is so high that overpricing has no market cost.

---

## 5. What the web app answers – and for whom

| Page | Answers | For whom |
|---|---|---|
| **Start / Insights** | RQ1, RQ3, RQ4, RQ5, RQ6: shares by category, portal, landlord, flat size; SHAP; time on market; history | city, press, researchers |
| **Karte** (map) | RQ2: overshoot by Bezirk and Bezirksregion, click → listings | city / Bezirk housing offices |
| **Mietcheck** | "What is the legal maximum rent for **my** flat?" – address, size, year, features → range, cap, € per month too much | tenants, tenant advice |
| **Explorer** | every listing with its assessment, features read from the text, duplicates on other portals | caseworkers, researchers |
| **Methodik** | how it works, limitations | everyone |

**Questions users can answer with the app:**
- *Tenant:* "Is my rent (or this offer) above the legal limit – and by how much per month?"
  "Which features would I need to prove to change that?"
- *Flat seeker:* "How much above the Mietspiegel are offers in my target district?"
- *Tenant advice service:* "Which current offers are over the cap even in the landlord's best case?"
  (strict interval = strong cases)
- *Bezirk / city:* "Where should we focus enforcement?" "How big is the furnished-flat loophole?"
  "Do state-owned companies keep to the law?"
- *Press / politics:* "How far have offers moved away from the Mietspiegel since 2015?"

Gaps in the app today: no confidence intervals or p-values shown yet; €/month overshoot per
Bezirk is not on the map yet (only the ratio / share).

---

## 6. Next steps

**Until the data freeze (early January 2027)**
1. Keep collecting (≥ 11 weeks of data → time on market becomes reliable).
2. Statistical tests: bootstrap CIs (RQ1), χ² / logistic regression (RQ2, RQ3), log-rank (RQ5).
3. Recover missing construction years (LLM / building data) → more assessable flats.
4. **Error analysis:** where are the engine and extraction wrong (per feature, per portal,
   geocoding level), manual check of the largest overshoots.
5. **Robustness analysis:** results under other priors, thresholds (P ≥ 80 % / 95 %), without
   PLZ-level locations, without first-occupancy flats, per portal.
6. Show CIs / p-values and € per month per Bezirk in the app.

**Possible further questions (not implemented yet)**
- **Price cuts:** do overpriced offers get cheaper the longer they are online?
- **Before/after 2015:** did asking rents change when the Mietpreisbremse started in June 2015?
  (the Wayback data covers 2011–2016 → difference-in-differences against exempt new builds)
- **Milieuschutz areas:** is the overshoot lower in social preservation areas?
- **Furnished loophole:** how much does "furnished" add, holding the flat constant (matching)?
- Optional: RWI-GEO-RED (ImmoScout research data) to fill 2017–2025 and cross-check the
  Wayback numbers.
- Other cities with a qualified Mietspiegel (Munich, Hamburg) – the edition is configuration.
- Thesis direction: longitudinal market study / causal effect of regulation.

---

## 7. Glossary

| Term | Meaning |
|---|---|
| Mietspiegel | official table of local comparative rents (Berlin 2026 edition) |
| Ortsübliche Vergleichsmiete | the comparative rent for a specific flat from the Mietspiegel |
| Mietpreisbremse | new rent ≤ 110 % of the comparative rent (exemptions exist) |
| Orientierungshilfe | the method to place a flat inside the Mietspiegel range by its features |
| Wohnlage | residential area quality (einfach / mittel / gut) per address |
| LOR | Berlin's statistical areas (Planungsräume, Bezirksregionen) |
| Nettokaltmiete | rent without heating and utilities – the amount the law refers to |
| Spatial CV | cross-validation where whole districts are held out, so the model is tested on unseen areas |
| SHAP | per-prediction contribution of each feature to the model output |
| Kaplan–Meier | estimate of "share still online after t days", correctly handling listings still online |
