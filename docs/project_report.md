# RentCheck Berlin – what we built and why

A walk through every part of the project: what it does, why it was done this way and which
alternatives were rejected. Numbers are from 20 Oct 2026 and change as collection continues
(current values: README, app). Short decision log: `docs/decisions.md`; formal method:
`docs/methodology.md`.

---

## 1. Question and customer

**Question.** How often, where and by how much do Berlin asking rents exceed the legal maximum
of the Mietpreisbremse (local comparative rent + 10 %, § 556d BGB)?

**Customer.** The city (Senatsverwaltung, Wohnungsaufsicht of the Bezirke) and tenant advice
services. The law is enforced only when a tenant complains; nobody has a systematic overview.
A secondary user is the tenant: the rent check tells them the legal maximum of their own flat.

**Why this is an urban-technology project.** It combines the city's open data (Mietspiegel,
official Wohnlage address register, LOR planning areas), live data acquisition from the rental
market and the law expressed as code, and returns results at the spatial units the city plans
with (Bezirk, Bezirksregion).

---

## 2. Data acquisition

### 2.1 Sources

| Source | Decision | Why |
|---|---|---|
| ImmoScout24 | public endpoints of the mobile app | largest Berlin portal; its web pages return 401 to scripts. The app route (learned from the open-source project Fredy) delivers structured JSON incl. coordinates, construction year, equipment and description. Approved by the project owner. |
| Kleinanzeigen | HTML (structured data embedded in the page) | many private landlords and sublets – important for the furnished/temporary loophole |
| inberlinwohnen.de | Livewire JSON of the page | the six state-owned housing companies: a natural comparison group (public vs private landlords) |
| Immowelt | disabled after one day | only the first, relevance-sorted page is reachable; everything else is behind DataDome bot protection. Over 16 h it showed the same 30 listings. |
| WG-Gesucht | not used | captcha |
| Kaggle | not used | grading rewards own acquisition; no current Berlin dataset with addresses and descriptions exists |

**No circumvention of bot protection** (no captcha solving, no proxies, no headless-browser
evasion). Where a portal blocks, we stop and document it. This keeps the project legally and
ethically defensible (`docs/legal_ethics.md`).

**Own collector instead of running Fredy.** Fredy (Node.js + headless browser) showed the
endpoints, but running it would mean a second language, a browser on the cluster and no control
over stored fields. Our Python collector stores time series (first/last seen, price changes),
removes personal data before saving and is testable like the rest of the code.

### 2.2 Historic data (2011–2016)

The Wayback Machine archived ImmoScout's Berlin search pages. We enumerated about 22,500
captures via its CDX API and wrote parsers for four page layouts (2010, 2012, 2014, 2016), incl.
old character encodings. Result: about 131,000 unique listings.
**Why:** it lets us compare today's asking rents with the years around the introduction of the
Mietpreisbremse (2015) – from the same portal, so like with like. Archived detail pages are
unusable (bot-challenge pages), other portals were archived too rarely.

### 2.3 Infrastructure: the BHT Kubernetes cluster

**Why the cluster and not the laptop:** collection must run for months without interruption; the
laptop is off at night. A previous project on the same cluster lost 10 days of data when nodes
were shut down – hence backups on a second storage system.

| Component | What | Why |
|---|---|---|
| Collector (Deployment) | one thread per portal; incremental search every 15 min, full sweep every 6 h, detail pages once | every new listing is seen within 15 min without re-downloading; the full sweep refreshes "last seen" for time on market |
| Hourly database backup | to a separate CephFS volume, 72 kept | a second storage backend; jobs always find data at most 1 h old |
| Processing (CronJob, every 3 h) | newest backup → full pipeline → `listings.parquet` | numbers stay current without the laptop |
| LLM extraction (CronJob on GPU, every 3 h) | reads new listing texts | see § 4 |
| Merge (CronJob) | processing again after the LLM run | new text features enter the data the same morning |
| Analysis (CronJob) | model, history, time on market | heavy computation belongs on the cluster, not the laptop |
| Monitoring | liveness probe on `status.json`, alert after 6 h without new listings, gap analysis | proves continuous collection ("collection gaps" in the data-quality panel) |

Collection started on 17 Oct 2026 15:51 UTC and has had no gap longer than 45 minutes since.

---

## 3. From listing to legal maximum

### 3.1 Normalisation and deduplication

Every portal is mapped to one schema; *unknown* is always `None`, never a guess. The same flat
often appears on several portals; we cluster listings with the same PLZ (and street), area ± 1 m²,
same rooms and floor and price ± 3 % (≤ 200 m when coordinates are exact); without a street, the
titles have to be similar. **Complete linkage** – a listing joins a cluster only if it matches every
member – prevents one vague record from chaining two flats together. Listings of the same portal
online at the same time stay separate (identical units of a new development). 39,347 listings →
30,522 flats (first seen 17 October to 16 December 2026). A sample check found an error in the first
version that counted state-owned flats twice (`docs/robustness.md`).

### 3.2 Location: Wohnlage and Ost/West

The Mietspiegel cell depends on the Wohnlage (einfach/mittel/gut) and, for some construction
periods, on Ost/West after the *old* district borders. We use the **official Wohnlage register
(400,505 addresses)** as geocoder, so the Wohnlage is the official one, not a model estimate.
Precision levels: address › coordinates › street › PLZ › Ortsteil. A hidden house number keeps
all Wohnlagen of the street (wider interval) instead of guessing.

### 3.3 Categories: regular, furnished, temporary

Furnished and temporary are **independent flags**, giving four groups. Legally they differ:
a furniture surcharge is allowed if reasonable; a lease for temporary use can fall outside the
Mietpreisbremse entirely (§ 549 (2) BGB). The headline result uses regular flats only; the other
groups are reported as loophole findings (87 % of furnished flats likely over the limit).

### 3.4 The Mietspiegel engine

`domain/` is pure business logic without I/O: the 189 table cells parsed from the official PDF
and the Orientierungshilfe (five feature groups, each moves the rent ±20 % of the half-span by
simple majority), period restrictions, energy values, reduced-equipment deduction, new-build
exemption. **Validated against the official online query: 24/24 cells identical.** We also found
that the online query ignores the period restrictions printed in the brochure (both modes are
implemented, `docs/validation.md`).

### 3.5 The law and the rule for new buildings

**The law.** The Mietpreisbremse ("rent brake", §§ 556d ff. BGB) limits the rent when a flat gets a
new tenant: at most 10 % above the local comparative rent (ortsübliche Vergleichsmiete).

**Two dates that are easy to confuse:**

| Date | What it is about | Meaning |
|---|---|---|
| June 2015 | the **contract** | the law applies in Berlin to contracts signed since then |
| 1 October 2014 | the **building** | flats first used and rented out after this day are exempt (§ 556f BGB) |

Both conditions must hold: a contract since June 2015 **and** a flat first used before the cut-off.

| Flat, rented out today | Does the limit apply? |
|---|---|
| built 1910 | yes |
| built 2005 | yes |
| built 2014 | depends on the day of first use |
| built 2020 | no, exempt |

**Why the law makes this exception.** A limit on new buildings could discourage investors from
building, and Berlin needs more flats.

**Not the Mietendeckel.** The Mietendeckel was a separate Berlin law of 2020 with fixed rent
limits. The Federal Constitutional Court struck it down in April 2021. This project does not use
it. In English we write *rent brake* for the Mietpreisbremse, because *rent cap* usually means the
Mietendeckel.

**What we did** (`domain/legal.py`):

| Construction year in the listing | Rule | Used in the statistics? |
|---|---|---|
| up to 2013 | limit applies | yes |
| 2014 | unclear: listings give the year, not the day of first use | no |
| 2015 or later | exempt | no |
| unknown, could be a new building | unclear | no |

**Why.** For an exempt flat an expensive rent is not a violation of the Mietpreisbremse. Counting
it as "over the limit" would make the result look worse than it is. If the year is missing or
ambiguous we do not guess. Where the text allows it, the construction period is narrowed down
("Altbau", for example), so such a flat can still be assessed.

**Effect** (17 October to 16 December 2026, 39,347 listings): 8,135 listings are exempt, and another
8,700 are left out only because the construction year is unknown or 2014. 9,895 listings (7,655
flats after removing duplicates, 5,566 of them regular) are assessed. The shares therefore describe
flats that are known to fall under the law, not all flats on the market.

---

## 4. Reading the listing text (LLM)

**Problem.** The Orientierungshilfe has ~90 features (e.g. "Einbauküche", "Parkett",
"Fußbodenheizung im Bad"). Listings mention them only in free text.

**Baseline:** regular expressions – precise (0.97) but they miss 62 % of mentions.

**Main method:** Qwen2.5-14B-Instruct running on the **BHT GPUs** (vLLM, guided JSON decoding)
fills a form: every feature is *true / false / unknown*. Decisions and why:

- **Local open model, not a commercial API** – no cost, no listing texts leave the university,
  reproducible.
- **14B as the working model, 72B only for reference labels** – the 14B (4-bit quantised) fits
  one GPU and reads thousands of listings in under an hour; the 72B is slower and needs the
  largest GPUs, so it was used once, to label the 300 evaluation listings independently.
- **Six short prompts instead of one long one** – one 86-field prompt lost recall; one prompt per
  feature group with shared definitions fixed this.
- **"false" only when explicitly stated** – the model may not infer absence from silence.

**Evaluation** (`docs/extraction_eval.md`): 300 listings, 46 features. Reference = labels by
Qwen2.5-72B with a separate prompt, then reviewed (174 documented corrections).

| | Precision | Recall | micro-F1 |
|---|---|---|---|
| Regex | 0.97 | 0.38 | 0.55 |
| LLM 14B | 0.80 | 0.84 | 0.82 |
| **LLM + regex (pipeline)** | 0.80 | 0.86 | **0.83** |

---

## 5. Uncertainty – the methodological core

Most listings state fewer than 15 of the ~90 features (median 5). Pretending to know the rest would
be dishonest, so we report two results:

1. **Strict interval (proof).** Every unknown is set to its landlord-friendliest and
   tenant-friendliest value. If the asking rent is above the limit even in the landlord's best
   case, it is *definitely over* (2,991 regular flats). Drawback: the interval is wide
   (median 4.85 €/m²), because rare negative features can never be ruled out.
2. **Monte-Carlo estimate (realistic).** Every unknown feature is drawn 1,000 times with its
   frequency in listings that the LLM read (*prior*); an unclear cell is drawn among its
   candidates. Result: the probability that the rent exceeds the limit. *Likely over* = P ≥ 90 %.
   The priors are deliberately **conservative**: positive features are advertised more often
   than they exist, negative ones are rarely written down – both push the comparative rent up,
   i.e. in the landlord's favour.

**Result:** 57 % of 5,566 regular flats likely over the limit (95 % interval 55–58 %); median 1.21×
the comparative rent; 282 € per month above the limit for the median flat that is likely over it.
Under other plausible assumptions the share stays between 51 % and 66 % (`docs/robustness.md`).

---

## 6. Analyses

### 6.1 Where and for whom (descriptive)

Shares by Bezirk, Bezirksregion (map), portal, landlord type, size and category. Key contrast:
**state-owned landlords 14 % likely over, commercial 65 %, private 70 %.**

### 6.2 What drives the overshoot – the ML model

**Target.** Asking rent ÷ comparative rent. Everything the Mietspiegel already prices in
(Wohnlage, age class, size, known features) is in the denominator, so the model explains the
overshoot **beyond** the Mietspiegel.

**Features.** Size, rooms, construction year, floor, energy value, Wohnlage, Ost/West, distance
to Alexanderplatz, coordinates, equipment (balcony, kitchen, lift, cellar, garden), condition,
portal, landlord type, number of features read from the text. **District names are not a
feature** – see validation.

**Validation: spatial cross-validation.** Folds are whole districts: the model is always tested
on districts it has never seen. With random folds, neighbouring flats land in training and test
and the model "remembers" the neighbourhood – the score looks better than it is. We report both
to show this leakage.

**Why gradient boosting, and why LightGBM.** We compared three models, as the brief asks for an
honest complexity trade-off:

| Model | R² spatial CV | MAE | R² random CV |
|---|---|---|---|
| mean (no model) | −0.01 | 0.35 | 0.00 |
| ridge regression (linear) | 0.32 | 0.28 | 0.33 |
| **gradient boosting (LightGBM)** | **0.41** | **0.25** | 0.50 |

- *Why boosting at all:* the effects are non-linear (construction year: post-war flats are
  offered well above the Mietspiegel, newer flats below; distance matters most in the centre and at
  the outskirts) and interact. A linear model cannot capture this; boosting gains +0.1 R² in the
  honest setting.
- *Why LightGBM rather than XGBoost, random forest or scikit-learn's boosting:*
  1. it computes **exact SHAP values itself** (`pred_contrib`) – no extra package, no
     approximation;
  2. it handles **missing values natively** – 37 % of the flats give no energy value, 14 % no
     construction year; LightGBM learns from "missing" instead of needing invented values;
  3. it handles **categorical features natively** (condition, portal);
  4. it is fast and the standard choice for tabular data of this size. XGBoost would have been
     equivalent; a random forest is usually weaker on tabular data and has no built-in SHAP.
- *Why not deeper models (neural networks):* about 5,800 flats with some 20 tabular features are few
  for a neural network, and boosted trees are usually at least as good on data like this. Shallow
  trees (15 leaves) and regularisation keep the model from overfitting.
- *Technical note:* LightGBM needs the OpenMP runtime; the cluster job therefore uses the full
  Python image.

**SHAP** splits each prediction into contributions per feature (game-theoretic, additive).
Mean |SHAP| ranks the drivers; the mean SHAP per value group shows the direction:

- **condition**: first occupancy +0.49, first occupancy after refurbishment +0.37 ratio points –
  exactly the listings where landlords may claim the modernisation exemption;
- **construction year**: +0.09 for 1918 to 1970, −0.15 for 1988 to 2013;
- **fitted kitchen**: +0.09 with, −0.07 without;
- **landlord type**: state-owned −0.14, commercial +0.02, private +0.07;
- **distance to the centre**: +0.08 within 4 km, −0.08 beyond 14 km. The portal adds almost nothing
  once these are known.

The model is descriptive (associations in asking rents), not causal.

### 6.3 Asking rents then and now

Historic ImmoScout listings (Wayback Machine) against today's ImmoScout listings; each listing
once per year; Ortsteil mapped to today's Bezirk through the official boundaries. Median asking
rent: **8.94 €/m² (2015) → 18.74 €/m² (2026), +110 %**, every district +85 % or more
(Marzahn-Hellersdorf +154 %). Around June 2015 the monthly medians stay at ~9 €/m² – no visible
effect of the Mietpreisbremse on asking rents, but the monthly samples are too noisy to claim one.

### 6.4 Mietspiegel 2024 → 2026

We parsed the Mietspiegel 2024 with the same parser (163 cells, spot-checked against the printed
table) and placed every assessed flat in both editions (same Wohnlage, region, construction
years, size; only flats with exactly one cell in each table and built before 2023, because the
2024 table ends with "2016 bis 2022"). **The comparative rent of the same flats rose by +7.4 %**
(median 7.16 → 7.82 €/m², 4,673 flats), similar in every Wohnlage (+6.4 % to +8.1 %). Asking
rents (median 18.74 €/m²) are about 2.4 times the comparative rent: the Mietspiegel follows the
existing tenancies, asking rents run far ahead.

### 6.5 Time on market

Do overpriced flats stay online longer? Time from first to last sighting, a flat counts as
offline after 12 h without a sighting, flats online at the start of collection are excluded
(unknown start). **Kaplan-Meier** estimation handles flats that are still online (censoring).
Only ImmoScout24 is used: Kleinanzeigen shows just its newest result pages, so listings drop out of
sight there after four to five days while still online. **Median: 9.8 days for flats likely over
the limit, 1.9 days for compliant ones.** The difference is larger than chance (log-rank test,
p < 0.001) and also exists within the same landlord, where it is smaller.

---

## 7. The apps

**Next.js + FastAPI (main).** Modern, interactive and close to what a real customer would use:
map (MapLibre, no external base map so it works offline), rent check, explorer, insights,
methods. **Streamlit (backup)** runs with one command and no Node.js. Both read the same
analysis code, so they always show the same numbers.

**Explorer design.** About 50 columns per flat. Instead of a table that scrolls sideways: four
pinned key columns plus one topic group at a time, a card view and a detail drawer with every
value, the features read from the text and the duplicates on other portals. Filters live in the
URL; the filtered list downloads as CSV.

**Visual rules** (validated palette): status colours always with icon and label, one blue ramp
for magnitudes, dark mode with its own colour steps.

---

## 8. Software quality

- Layered architecture: `collector` → `storage` → `domain` (pure, no I/O) → `processing` /
  `analysis` → `api` / `app`. Portals, extractors and the geocoder are interfaces; adding a
  portal means adding one adapter file.
- Typed (Pydantic models, `mypy --strict`), structured logging, configuration in `config.yaml`.
- Tests: 84 % coverage, 100 % on the engine and legal rules, an end-to-end pipeline test on a
  fixture database, no network in tests. GitHub Actions run lint, type checks, tests and the web
  build on every push; pre-commit hooks run the same checks locally.

---

## 9. Limitations

- Asking rents are not contract rents; expensive flats may stay online longer (selection bias –
  76 % of the flats already online on day 1 are likely over the limit, but only 53 % of those that
  appeared later).
- Exemptions (previous rent, modernisation) are invisible in listings → "likely over", never
  "illegal".
- The Orientierungshilfe is not part of the qualified Mietspiegel (BGH VIII ZR 110/04).
- Text features carry extraction errors (F1 0.83).

## 10. Next steps

- Tests of the landlord and district differences; error analysis of the overshoot model; price cuts.
- Collection ended on 24 December 2026; slides from the frozen data in January.
- Thesis directions: months of longitudinal data, other cities, Milieuschutz, better placement
  within the span.
