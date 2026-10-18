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
7. **Cap**: Mietpreisbremse = 110 % of the local comparative rent (OVM).

## 2. Two ways of handling missing information

Listings never state all ~90 Orientierungshilfe features. We report two complementary results.

**Strict interval (proof).** Every unknown feature, unknown Wohnlage, region or construction
period is set to its most landlord-friendly and most tenant-friendly value. Classes:

| class | condition |
|---|---|
| definitely over | asking rent > cap even for the highest possible OVM |
| definitely compliant | asking rent ≤ cap even for the lowest possible OVM |
| possibly over | in between |

"Definitely over" means *over unless an exemption we cannot observe applies* (previous rent,
comprehensive modernisation, § 556e/f BGB). Because rare negative features ("kein
Handwaschbecken") can never be excluded, the strict interval is wide (median 5.5 €/m²).

**Probabilistic estimate (realistic).** Each unknown feature is drawn with a prior, each unclear
cell uniformly from its candidates; 1,000 Monte-Carlo draws per listing give the OVM
distribution and *P(asking rent > cap)*. Classes: likely over (P ≥ 0.9), likely compliant
(P ≤ 0.1), uncertain. Priors = share of LLM-read listings that state the feature, clipped to
[0.01, 0.95] (`analysis/probabilistic.py`, `data/processed/feature_priors.json`).

This prior choice is **conservative for the claim "overpriced"**: positive features are what
listings advertise, so their stated share is an upper estimate for a flat that does not mention
them; negative features are rarely written down, so their 1 % floor is low. Both push the OVM
up, i.e. towards the landlord. Seeds are derived from listing ids (reproducible).

## 3. Duplicates

The same flat often appears on several portals (`processing/dedup.py`): same PLZ (and street,
and ≤ 200 m when coordinates are exact), area ±1 m², same rooms, price ±3 %; complete linkage so
a vague record cannot chain two flats. Listings on the same portal that are online at the same
time are different flats (identical units of a development); a repost replaces the old listing.
Statistics use one canonical record per cluster (most complete record).

## 4. Known limitations

- Listings ≠ concluded leases; expensive flats may stay online longer (selection bias).
- Exemptions (previous rent, modernisation) are not observable; *comprehensive modernisation*
  mentioned in the text is flagged.
- The Orientierungshilfe is not part of the qualified Mietspiegel (BGH VIII ZR 110/04); the
  table cell is.
- Text features carry extraction errors (pipeline micro-F1 0.83 against reviewed silver labels).
- Not legal advice.
