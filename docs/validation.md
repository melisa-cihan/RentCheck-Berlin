# Engine validation against the official Mietspiegel query

`mietcheck validate-engine` draws random cases and runs each one through the official online
query (mietspiegel.berlin.de → Mietspiegelabfrage) and through our engine.

Case design (seed 7, n = 24): addresses sampled from the official Wohnlage register,
stratified by Wohnlage (einfach/mittel/gut) × region (Ost/West); random construction period
valid for the region, random size 25–140 m², 0–12 random Orientierungshilfe features and a
random option of the insulation/energy block. Results: `data/processed/validation_abfrageservice_*.csv`.

## Results (2026-10-17)

| Check | Brochure mode (default) | Online-tool mode |
|---|---|---|
| Cases compared | 24 / 24 | 24 / 24 |
| Mietspiegel cell (lower/mean/upper) identical | **24 / 24** | **24 / 24** |
| OVM identical (± 0.01 €/m²) | 20 / 24 (all 4 differences: period restrictions, see below) | **24 / 24** |
| Wohnlage of our address matcher | 22 / 24 exact, 2 / 24 as a two-value set containing the official value | same |

## Finding: the online query ignores the period restrictions of the brochure

All four differences in brochure mode are features that the brochure (section 11, p. 22–24)
restricts to certain construction periods, e.g. "Hochwertiger Bodenbelag in der Küche (gilt für
Baualtersklassen bis einschließlich 2009)" or "Ceran-/Induktionskochfeld (… bis einschließlich
2001)". The online query counts them for buildings from 2010–2024 as well. With
`--like-online-tool` (period restrictions switched off) our engine reproduces the online result.

Our default follows the brochure, because the brochure is the published Mietspiegel; the
difference is at most one feature group (20 % of a half-span, typically 0.5–1.0 €/m²).

## Other confirmations
- Group balance by simple majority, group result capped at ±1 (the online page displays e.g.
  "−2" for a group but applies −20 %).
- Insulation item and energy items form one alternative block (online: one radio group).
- Reduced-equipment deduction of 0.33 €/m² for flats built until 1949 (section 9.4).
- Ost/West split for 1973–1990 by the old district borders, West-Staaken in the East.
