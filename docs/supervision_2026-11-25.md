# MietCheck Berlin – supervision briefing (25 Nov 2026)

Melisa Cihan · Applications 2: Urban Technologies · BHT

Numbers: data as of 19 Nov 2026 (collection running since 17 Oct 2026). All results are
preliminary until the data freeze in early January 2027.

> **Superseded:** the final results are in the [README](../README.md) and in
> [robustness.md](robustness.md). A later correction of the duplicate detection changed the main result.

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

## 2. The law and how we decide whether a rent is too high

### What the Mietpreisbremse says
- **§ 556d BGB:** in areas with a tight housing market – all of Berlin, designated by state
  ordinance – the rent at the start of a new lease may be at most **10 % above the local
  comparative rent**.
- The **local comparative rent** (ortsübliche Vergleichsmiete) is what comparable flats in
  comparable locations cost. In Berlin it is read from the official **Mietspiegel**.
- It concerns the **net cold rent** (Nettokaltmiete: without heating and utilities).
- **Exceptions:**
  - **§ 556f:** new builds first used or let after **1 Oct 2014**, and the first lease after a
    comprehensive modernisation, are exempt.
  - **§ 556e:** if the **previous tenant already paid more**, the landlord may ask for that
    amount (Vormiete); the same holds for modernisations in the last three years.
  - Flats let only for **temporary use** (§ 549 BGB) are exempt; for **furnished** flats a
    furniture surcharge may be added on top – both are used as loopholes.
- **Enforcement:** only if the tenant complains in writing (Rüge, § 556g); the landlord then has
  to pay back the excess. Nobody checks automatically – that is the gap MietCheck addresses.
- Stronger thresholds that we also flag: **> 20 %** above the comparative rent can be an
  administrative offence (Mietpreisüberhöhung, § 5 WiStG), **> 50 %** can be a crime
  (Mietwucher, § 291 StGB) – both need further conditions, so we only report them as severity.

### How the Mietspiegel gives a comparative rent – the parameters
1. **Table cell** (189 cells in 2026), chosen by
   - **construction year class** (e.g. until 1918, 1919–1949, …, 2003–2013),
   - **living area class** (e.g. 40–60 m²),
   - **Wohnlage** of the address: einfach / mittel / gut (from the official register),
   - for some year classes **East or West Berlin**.
   Each cell has a **lower value, a mean and an upper value** in €/m².
2. **Position inside the range (Orientierungshilfe):** features in **five groups** –
   bathroom, kitchen, flat, building, surroundings. Each group has positive features
   (e.g. fitted kitchen, parquet, lift) and negative features (e.g. no shower, single glazing).
   - In each group: more positives than negatives → group counts **+1**; more negatives →
     **−1**; otherwise 0.
   - Sum over the five groups (−5 … +5). **Each point moves the rent 20 % of the distance**
     from the mean to the upper (or lower) value.
3. **Comparative rent** = that position in €/m² × living area.
4. **Legal maximum** = comparative rent × **1.10**.

### Worked example (illustrative numbers)
Altbau 1910, 60 m², Wohnlage mittel, cell: lower 7.00 · mean 9.00 · upper 12.00 €/m².
Groups: bathroom +1, kitchen +1, flat 0, building −1, surroundings +1 → sum **+2**.

| Step | Calculation | Result |
|---|---|---|
| comparative rent | 9.00 + 2 × 0.20 × (12.00 − 9.00) | 10.20 €/m² |
| legal maximum | 10.20 × 1.10 × 60 m² | **673 €/month** |
| asking rent | from the listing | 950 €/month |
| result | 950 − 673 | **277 € per month too much**, ratio 1.55 |

### Why we give a range and a probability, not one number
Listings mention only a few of the ~90 features. So we compute:
- **Strict range:** all unknown features set in the landlord's favour → highest possible
  comparative rent; and in the tenant's favour → lowest.
  - asking rent above the cap **even in the landlord's best case** → **definitely over**;
  - below the cap even in the tenant's best case → **definitely compliant**;
  - in between → **possibly over**.
- **Probability:** unknown features are filled in randomly with how often they occur in Berlin
  listings, 1,000 times per flat (Monte Carlo) → share of runs above the cap = **P(over cap)**.
  P ≥ 90 % → *likely over*, P ≤ 10 % → *likely compliant*, otherwise *uncertain*.
- **Not assessable:** new builds from 2014 (exempt) and flats without construction year.
- We say **"likely over the cap", never "illegal"**: the previous rent or a modernisation could
  justify a higher rent, and they are not visible in a listing.

---

## 3. The pipeline explained simply

Think of it as a factory line. Each step solves one problem.

| # | Step | What it means | Why we need it |
|---|---|---|---|
| 1 | **Scraping** (data collection) | A program visits the rental websites every 15 minutes, like a person scrolling the search results, and saves every new flat: rent, size, address, year, description text. | There is no ready dataset of current Berlin listings with addresses and texts. |
| 2 | **Cleaning** | Bring all websites into one format: "1.200,00 €" and "1200" both become 1200; drop flat swaps, shared rooms, subsidised flats. | Each website writes things differently; some ads are not normal rentals. |
| 3 | **Deduplication** | The same flat is often advertised on two websites, or twice on one. We find these pairs (same postcode, street, size, rooms, price) and count the flat only once. | Otherwise one flat counts twice and the shares are wrong. |
| 4 | **Geocoding** | Turn the address into a place on the map and look up its official **Wohnlage** (einfach / mittel / gut) and district. | The legal rent depends on the Wohnlage – without location no Mietspiegel cell; and we need it for the map. |
| 5 | **LLM (AI reads the text)** | A large language model (Qwen, a free ChatGPT-like model, running on the university's GPU) reads each description and answers yes/no/unknown for features like "fitted kitchen", "parquet", "balcony", "lift". | These features change the legal rent, but they are only written in free text. Simple keyword search (regex) misses many: "EBK", "Küche wird übernommen", "kein Balkon". Measured by F1 (balance of precision and recall), LLM + keyword search reaches 0.83, keyword search alone 0.55. |
| 6 | **Mietspiegel engine** | Our code does what the official calculator does: pick the table cell, count the features, compute the comparative rent and the legal maximum. | This is the core: law turned into code. Checked against the city's calculator: 24/24 identical. |
| 7 | **Uncertainty** | Missing features → range + probability (section 2). | Honest results instead of a fake exact number. |
| 8 | **Analysis** | Shares by district, landlord, flat type; how long offers stay online; old vs new rents; a model that explains *why* (step 9). | Answers the research questions. |
| 9 | **Model + SHAP** | A machine-learning model (LightGBM) learns how much each flat's rent is above the Mietspiegel from its features. **SHAP** then tells, for each feature, how much it pushed the result up or down – e.g. "first occupancy after renovation adds +0.3". | The Mietspiegel already prices in age, size and location; the model shows what landlords charge *extra* for beyond that. |
| 10 | **App** | Website with map, rent check, list of all listings and charts. | So the city, tenant advisers and tenants can use the results. |

**Simple explanation of the ML terms**
- **LightGBM** = many small decision trees ("if built before 1918 and in Mitte, then …") added
  together. Good on tables with mixed data, fast, handles missing values.
- **Spatial cross-validation** = test the model on districts it has never seen. Otherwise
  neighbouring flats leak into the test and the model looks better than it is (R² 0.49 vs
  honest 0.38).
- **R²** = share of the differences between flats the model can explain (0.38 = 38 %).
- **SHAP** = for each prediction, splits the result into contributions of each feature, like a
  receipt (illustrative numbers): "base value 1.3 + first occupancy +0.3 + central location +0.1 − old building −0.05".
- **F1 / precision / recall (sensitivity)** = how good the LLM is: precision = of what it said
  "yes", how much was right (0.80); recall = of all real features, how many it found (0.86);
  F1 = the balance of both (0.83).
- **Kaplan–Meier** = curve "share of offers still online after t days", correct even for offers
  that are still online today.

---

## 4. Pipeline – technical details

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
- Evaluated on **300 listings**, 46 features. The reference is a **silver standard**: labelled by
  the larger Qwen2.5-72B, then 174 documented corrections based on keyword evidence and text
  patterns. It is not a fully manual gold standard; a human spot-check of 20 listings is still open.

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

## 5. Data and target – answers to the professor's questions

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
7. ML with **spatial** cross-validation (random CV would leak: R² 0.49 vs honest 0.38) and SHAP.
8. Survival analysis with censoring (Kaplan–Meier).

---

## 6. Research questions

**Main question:** *How often, where and why do Berlin asking rents exceed the legal maximum of
the Mietpreisbremse – and does the market react to it?*

| # | Question | Result type | Status | Current answer (preliminary) |
|---|---|---|---|---|
| RQ1 | **How often?** Share of regular flats above the cap, and by how much in €/month | share + CI, median € | ✅ share, ⏳ CI | 2,489 of 4,665 (**53 %**) likely over, 1,202 uncertain; 63 % of the decided cases |
| RQ2 | **Where?** Which Bezirke / LOR regions have the highest overshoot? | map + test | ✅ map, ⏳ χ² test | map by 12 Bezirke and 143 Bezirksregionen |
| RQ3 | **Who and what?** Furnished vs unfurnished, first occupancy, landlord type | shares + **p-value** | ✅ shares, ⏳ test | furnished 93 % over; state-owned 29 % vs commercial 74 % (data of 20 Oct) |
| RQ4 | **Why?** Which features explain the overshoot beyond the Mietspiegel? | R², MAE, SHAP | ✅ | LightGBM R² 0.38 (spatial CV, n = 4,529) vs 0.31 linear; strongest features (mean absolute SHAP): condition (incl. first occupancy), fitted kitchen, construction year, energy value, distance to the centre |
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

## 7. The web app – features, and what it answers for whom

### All features
**Mietcheck – check your own flat or an offer** (page "Mietcheck")
- Enter **street, house number, living area, construction year, net cold rent**, optionally the
  energy value.
- The app finds the address in the official register → Wohnlage and Mietspiegel cell.
- Tick the features you know (in the five groups: bathroom, kitchen, flat, building,
  surroundings); unknown ones stay open.
- Result:
  - **legal maximum per month** and the comparative rent,
  - verdict *over the cap / possibly over / within the cap*,
  - **"at least X € per month too much"** (if no exception applies),
  - a **rent scale** showing the strict range, the 80 % band of the estimate and the cap line;
  - ticking more features narrows the range live.
- Hint to tenant advice (not legal advice).

**Karte – map**
- Choropleth of **12 Bezirke or 143 Bezirksregionen (LOR)**.
- Switch the measure: **share over the cap** or **median rent / comparative rent**.
- Filter by category (regular, furnished, temporary).
- Click an area → its numbers → button **"Wohnungen im Explorer"** opens its listings.

**Explorer – all listings**
- Table of every listing with filters (Bezirk, PLZ, portal, category, verdict, …), search and
  sorting (e.g. by probability of being over the cap), paging.
- **Column groups** instead of horizontal scrolling (e.g. rent, comparative rent, location,
  features) – all columns available, a few at a time.
- **Detail drawer** per flat: rent and legal maximum, features the AI read from the text, the
  same flat on other portals (duplicates), link to the original ad.
- **CSV export** of the filtered list.

**Start + Insights – charts**
- Key numbers: listings collected, assessable flats, share likely over, median overshoot.
- New flats per day; distribution of rent / comparative rent.
- Shares by **category** (furnished / temporary loophole), **portal**, **landlord type**,
  **flat size**, **Bezirk**.
- **"Was treibt die Überschreitung?"** – model comparison (mean vs linear vs LightGBM) and SHAP:
  most important features and direction of their effect.
- **"Wie lange bleiben Angebote online?"** – time on market by verdict (Kaplan–Meier).
- **"Angebotsmieten damals und heute"** – median €/m² per year 2011–2016 vs 2026, by Bezirk;
  Mietspiegel 2024 → 2026.

**Methodik** – how everything works and its limits; light/dark mode; runs on the BHT cluster.

### Which question each page answers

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

## 8. Next steps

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

## 9. Glossary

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
