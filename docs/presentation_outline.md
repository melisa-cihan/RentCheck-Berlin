# Presentation outline (15 min + 5 min discussion)

Numbers: listings first seen 17 Oct to 16 Dec 2026 (model, asking rents and time on market: up to 23
Dec). Check them once more after the final run in January (`data/processed/*.json`). The lecturer
plays a customer from the city (e.g. Senatsverwaltung für Stadtentwicklung, Wohnungsaufsicht of a
Bezirk).

## Storyline

| # | Min | Slide / demo | Message | Source in the repo |
|---|---|---|---|---|
| 1 | 0:00–1:00 | **Hook**: one real listing (anonymised): Charlottenburg, Altbau 1914, 92 m², 1,980 € net cold. Legal maximum under the Mietpreisbremse: about 1,315 €. | 665 € a month over the limit – and nobody checks. | Explorer → detail drawer |
| 2 | 1:00–2:00 | Problem & customer | The Mietpreisbremse only works if someone compares asking rents with the Mietspiegel; tenants rarely do, the city has no overview. Urban tech: open city data + scraping + law as code. | `docs/methodology.md` §1 |
| 3 | 2:00–4:00 | **Data acquisition** | Own collection on the BHT cluster since 17 Oct (ImmoScout mobile API, Kleinanzeigen, inberlinwohnen; Immowelt/WG-Gesucht blocked → documented). 15-min cadence, hourly backups, 3-hourly processing. 131,000 historic listings from the Wayback Machine. Official geodata: 400,505 addresses → Wohnlage. Mietspiegel PDF parsed. | `docs/data_sources.md`, `docs/cluster.md` |
| 4 | 4:00–6:00 | **Engine + uncertainty** (methodological core) | Mietspiegel 2026 as code (189 cells, Orientierungshilfe with 5 groups). Listings never state all ~90 features → strict interval (proof) and Monte-Carlo estimate (realistic). Validated: 24/24 cells identical with the official online query. | `docs/validation.md`, §2 of methodology |
| 5 | 6:00–7:00 | **Extraction evaluation** | Regex vs LLM (Qwen2.5-14B on the BHT GPUs): micro-F1 0.55 → 0.83 on 300 listings, 46 features; reference labelled by a 72B model and reviewed (174 corrections). | `docs/extraction_eval.md` |
| 6 | 7:00–9:30 | **Findings** | 57 % of 5,566 regular flats likely over the limit (51–66 % under other assumptions), median 1.21× the comparative rent; the median flat over the limit costs 282 €/month too much. Furnished: 87 % over (1.78×). State-owned landlords: 14 % vs 65 % commercial and 70 % private. Asking rents 8.94 €/m² (2015) → 18.74 €/m² (2026), +110 %, at least +85 % in every district – while the Mietspiegel rose only +7.4 % from 2024 to 2026 for the same flats. | Insights page, map |
| 7 | 9:30–11:00 | **ML + SHAP** | Gradient boosting with spatial CV by district: R² 0.41 vs 0.32 linear (random CV would claim 0.50 → leakage). Drivers beyond the Mietspiegel: first occupancy (+0.4–0.5 ratio points), construction year, fitted kitchen, landlord type, centrality. | Insights → "Was treibt die Überschreitung?" |
| 8 | 11:00–13:30 | **Live demo** | (1) Mietcheck with the example address, (2) map Bezirk ↔ Bezirksregion, (3) explorer: filter "möbliert", open a listing, show features and duplicates. | Next.js app (Streamlit as fallback) |
| 9 | 13:30–14:30 | Limitations & ethics | Offers ≠ leases, unobservable exemptions, selection bias; public data only, no bot-protection workarounds, no personal data. | `docs/legal_ethics.md` |
| 10 | 14:30–15:00 | Next steps / thesis | Months of data (time on market, price cuts), Mietspiegel 2024 → 2026, other cities (Munich, Hamburg), Milieuschutz effect, Mietkataster. | README "Future work" |

## Demo script (2.5 min)

1. `make api` and `make web` before the talk; open http://localhost:3000 (dark mode off for the
   projector). Fallback: `make app` (Streamlit), screenshots in the slides.
2. **Mietcheck**: Holzmannstraße 10, 12099 · 60 m² · 1910 · 950 € → "über der Grenze, mindestens
   168 €/Monat". Tick two features (e.g. Einbauküche, Parkett) → the range moves. Point at the
   rent scale: strict range, 80 % band, limit line.
3. **Karte**: Bezirke → switch to Bezirksregionen → click Friedrichshain-Kreuzberg → "Wohnungen
   im Explorer".
4. **Explorer**: category "nur möbliert", sort by P(über Grenze); open a listing → features read
   from the text, the same flat on another portal; switch column group "Vergleichsmiete".

## Likely questions

- **Isn't scraping illegal?** Public pages only, no login, no circumvention of bot protection
  (blocked portals were dropped), polite rate, research exception (§§ 44b, 60d UrhG), no personal
  data stored, raw texts never published.
- **Selection bias?** Yes: offers, not leases; expensive flats may stay online longer. Of the
  flats already online on day 1, 76 % are likely over the limit; of those that appeared later,
  53 %. We report both, and time on market explains why: overpriced flats stay online longer
  (median 9.8 vs 1.9 days, p < 0.001).
- **Exemptions (previous rent, modernisation, new builds)?** New builds after Oct 2014 are
  excluded when the text or year says so; the others are invisible in listings → "likely over",
  never "illegal". The model shows first-occupancy listings drive the overshoot, i.e. exactly
  where the modernisation exemption may be claimed.
- **Why intervals and Monte Carlo, not one number?** Most listings state fewer than 15 of ~90
  features; one number would hide that. The strict interval is a proof (2,991 flats over even in the
  landlord's best case); the probabilistic estimate is the realistic view, with conservative priors.
- **Why not Kaggle?** No current Berlin dataset with addresses, descriptions and time stamps; the
  grading rewards own acquisition; the own data allow the legal check at address level.
- **How good is the LLM?** Evaluated against 300 reviewed labels: precision 0.80, recall 0.86;
  regex alone misses 62 % of mentions.
- **Why gradient boosting?** Spatial CV: +0.1 R² over the linear model. Random CV would overstate
  quality by a fifth – we show both.
- **Is the Orientierungshilfe binding?** No (BGH VIII ZR 110/04); the Mietspiegel table is. We
  show the table cell and treat the Orientierungshilfe as the placement method courts commonly use.
