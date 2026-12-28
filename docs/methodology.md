# Methodology

## 1. From listing to legal maximum

1. **Collection** (`collector/`): ImmoScout24 (mobile API), Kleinanzeigen, inberlinwohnen.de;
   search pages every 15 min, every detail page once; personal data removed in the adapters.
2. **Normalisation** (`processing/normalize.py`): one portal-independent record; `None` always
   means *unknown*.
3. **Location** (`geo/`): matched against the official Wohnlage 2026 address register (400,505
   addresses) → Wohnlage, Ost/West (old district borders, as the Mietspiegel requires), LOR
   planning area. Precision levels: address › coordinates › street › PLZ › Ortsteil; a hidden
   house number keeps the set of Wohnlagen on that street.
4. **Text features** (`extraction/`): regex baseline + Qwen2.5-14B on the BHT GPU cluster
   (six prompt parts, shared field definitions). Evaluation: `docs/extraction_eval.md`.
5. **Scope**: excluded are listings without net cold rent or area, flat swaps, WG rooms and
   WBS flats (rent likely regulated). Furnished and temporary lets are separate categories.
   New buildings first let after 1 Oct 2014 are exempt (§ 556f BGB) → *not assessable*.
6. **Mietspiegel engine** (`domain/`): table cell (Wohnlage × construction period × area,
   Ost/West, Wendewohnungen), Spanneneinordnung after the Orientierungshilfe (five groups,
   simple majority, ±20 % of the half-span each, period restrictions, energy values),
   reduced-equipment deduction. Validated against the official online query
   (`docs/validation.md`: 24/24 cells, 24/24 OVM in the online tool's mode).
7. **Limit**: Mietpreisbremse = 110 % of the local comparative rent (OVM).

## 2. Two ways of handling missing information

Listings never state all ~90 Orientierungshilfe features. We report two complementary results.

**Strict interval (proof).** Every unknown feature, unknown Wohnlage, region or construction
period is set to its most landlord-friendly and most tenant-friendly value. Classes:

| class | condition |
|---|---|
| definitely over | asking rent > limit even for the highest possible OVM |
| definitely compliant | asking rent ≤ limit even for the lowest possible OVM |
| possibly over | in between |

"Definitely over" means *over unless an exemption we cannot observe applies* (previous rent,
comprehensive modernisation, § 556e/f BGB). Because rare negative features ("kein
Handwaschbecken") can never be excluded, the strict interval is wide (median 4.85 €/m²).

**Probabilistic estimate (realistic).** Each unknown feature is drawn with a prior, each unclear
cell uniformly from its candidates; 1,000 Monte-Carlo draws per listing give the OVM
distribution and *P(asking rent > limit)*. Classes: likely over (P ≥ 0.9), likely compliant
(P ≤ 0.1), uncertain. Priors = share of LLM-read listings that state the feature, clipped to
[0.01, 0.95] (`analysis/probabilistic.py`, `data/processed/feature_priors.json`).

This prior choice is **conservative for the claim "overpriced"**: positive features are what
listings advertise, so their stated share is an upper estimate for a flat that does not mention
them; negative features are rarely written down, so their 1 % floor is low. Both push the OVM
up, i.e. towards the landlord. Seeds are derived from listing ids (reproducible).

## 3. Duplicates

The same flat often appears on several portals (`processing/dedup.py`): same PLZ (and street,
and ≤ 200 m when coordinates are exact), area ±1 m², same rooms and floor, price ±3 %; if a
listing gives no street, the titles have to be similar. Complete linkage, so a vague record cannot
chain two flats. Listings on the same portal that are online at the same time are different flats
(identical units of a development); a repost replaces the old listing. Statistics use one canonical
record per cluster (most complete record); a flat that is also on inberlinwohnen counts as
state-owned. 39,347 listings up to 16 December are 30,522 flats. Sample check:
`docs/robustness.md`.

## 4. What drives overpricing (hedonic model)

`analysis/model.py`, `mietcheck model` → `data/processed/model.json`.

- **Target**: asking rent / median estimate of the local comparative rent, for regular flats
  (ratio 0.3–4; outside that range the rent is a typo). Everything the Mietspiegel prices in is
  already in the denominator, so the model explains the overshoot *beyond* the Mietspiegel.
- **Features**: size, rooms, construction year, floor, energy value, Wohnlage, Ost/West,
  distance to Alexanderplatz, coordinates, equipment flags, condition, portal, landlord type,
  number of features read from the text. District names are not a feature.
- **Validation**: spatial cross-validation with districts as groups (the model is always tested
  on districts it has not seen), compared with random folds to show the leakage effect.
- **Models**: mean predictor, ridge regression (one-hot, imputed) and gradient boosting
  (LightGBM, shallow trees). Contributions per flat are exact tree SHAP values computed by LightGBM
  (`pred_contrib`).

Result (data as of 23 Dec 2026, 5,771 flats):

| model | R² spatial CV | MAE | R² random CV |
|---|---|---|---|
| mean | −0.01 | 0.35 | 0.00 |
| ridge | 0.32 | 0.28 | 0.33 |
| gradient boosting | **0.41** | **0.25** | 0.50 |

Boosting is worth its complexity (+0.1 R² over the linear model in the honest spatial setting);
random folds overstate the quality by about a fifth. The strongest driver is the condition (first
occupancy +0.49 ratio points, after refurbishment +0.37 – exactly where landlords may invoke the
modernisation exemption), followed by the construction year (+0.09 for 1918 to 1970, −0.15 for 1988 to
2013), a fitted kitchen (+0.09 with, −0.07 without), the landlord type (state-owned −0.14, private
+0.07) and the distance to the centre (+0.08 within 4 km, −0.08 beyond 14 km). The portal adds almost
nothing once these are known. The model is descriptive: it shows associations in asking rents, not
causes.

## 5. Asking rents then and now

`analysis/history.py`, `mietcheck history` → `data/processed/rent_history.json`. The Wayback
Machine archived ImmoScout24's Berlin search pages from 2011 to 2016 (about 22,500 captures,
four page layouts, `historic/parsers.py`). Each listing counts once per year (first
observation); the Ortsteil in the address is mapped to today's Bezirk through the official
Ortsteil boundaries. The current side uses only today's ImmoScout listings, so both sides come
from the same portal; the same plausibility bounds (3–45 €/m², 15–300 m²) apply to both.

| year | listings | median €/m² |
|---|---|---|
| 2011 | 3,672 | 7.80 |
| 2012 | 25,006 | 7.91 |
| 2013 | 11,588 | 8.46 |
| 2014 | 31,903 | 8.55 |
| 2015 | 43,438 | 8.94 |
| 2016 | 21,734 | 8.89 |
| 2026 | 16,751 | 18.74 |

The median asking rent per m² more than doubled since 2015 (+110 %); by Bezirk the increase ranges
from +85 % (Steglitz-Zehlendorf) to +154 % (Marzahn-Hellersdorf). Caveats: asking rents are not
contract rents; the archive captured search pages irregularly (more listings in some years than
others); 2026 covers 17 October to 23 December. Around the introduction of the Mietpreisbremse (June
2015) the monthly medians stay at about 9 €/m² with no visible break; the monthly samples depend on
which pages the archive captured, so we do not read an effect into them.

## 6. Mietspiegel 2024 → 2026 and time on market

`analysis/mietspiegel_change.py`: every assessed regular flat (built before 2023, exactly one
cell in each edition) is placed in the Mietspiegel 2024 and 2026; the cell means are compared.
Result: +7.4 % median change (7.16 → 7.82 €/m², 4,673 flats).

`analysis/time_on_market.py`: days from first to last sighting; offline after 12 h without a
sighting (two full sweeps); listings online at the start of collection are excluded; Kaplan-Meier
estimate per class with right-censoring for flats still online. Medians are reported once a
group has at least 30 flats off the market. Only ImmoScout24 is used: Kleinanzeigen shows just its
newest result pages, so listings drop out of sight there after four to five days while still
online. Result: median 9.8 days for flats likely over the limit, 1.9 days for compliant ones. The
difference is larger than chance, also within the same landlord (log-rank tests, p < 0.001).

Both ran in the cluster CronJob `mietcheck-analysis` every 3 hours until the collection ended on
24 December 2026.

## 7. Known limitations

- Listings ≠ concluded leases; expensive flats may stay online longer (selection bias).
- Exemptions (previous rent, modernisation) are not observable; *comprehensive modernisation*
  mentioned in the text is flagged.
- The Orientierungshilfe is not part of the qualified Mietspiegel (BGH VIII ZR 110/04); the
  table cell is.
- Text features carry extraction errors (pipeline micro-F1 0.83 against reviewed silver labels).
- Not legal advice.
