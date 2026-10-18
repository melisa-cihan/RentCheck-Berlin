# Feature extraction – evaluation

## Setup
- **Sample:** 300 listings (150 ImmoScout, 150 Kleinanzeigen; descriptions ≥ 600 characters;
  seed 42; `mietcheck labels sample --n 300`).
- **Fields:** 46 (`extraction.definitions.EVAL_FIELDS`): every feature that ≥ 2 % of 3,155
  listings mention, plus *wg_room* and *whg_kein_balkon*. The other ~40 Orientierungshilfe
  features are too rare in listings to evaluate on any realistic sample.
- **Reference (reviewed silver standard):** labels by Qwen2.5-72B-Instruct-AWQ with a separate
  three-way prompt (`labels.silver`), then two review passes (`data/labels/review_corrections.csv`,
  174 documented corrections, each with a reason):
  1. keyword evidence on 15 fields (e.g. *Neubau* labelled Erstbezug, open kitchen labelled
     Einbauküche, renovation labelled comprehensive modernisation, "Dusche und Badewanne" missed);
  2. fields with low agreement between 72B and 14B, corrected by explicit text patterns (e.g.
     floor heating "in allen Räumen" implies the bathroom; generic "hochwertige Sanitärausstattung"
     is not a high-quality wall/floor covering; "großes Bad" without area is not > 8 m²).
- **Evaluated:** regex baseline, Qwen2.5-14B-Instruct-AWQ (six prompt parts with the shared
  definitions), and the combination used by the pipeline (LLM merged over regex).
- **Positive class:** feature explicitly present (label *ja*).

## Results (2026-10-18, extraction with sharpened definitions)

| Extractor | Precision | Recall | micro-F1 | macro-F1 |
|---|---|---|---|---|
| Regex | 0.97 | 0.38 | 0.55 | 0.40 |
| LLM 14B | 0.80 | 0.84 | 0.82 | 0.72 |
| **LLM + regex (pipeline)** | **0.80** | **0.86** | **0.83** | **0.76** |

Development: the first version (one 86-field prompt, 14 fields, unreviewed labels) reached
lower and partly misleading scores; splitting the prompt, sharp definitions and the label
review raised e.g. *ruhige Lage* from 0.18 (regex) to 0.92, *hochwertiger Boden* from 0.71 to
0.90 and *Erstbezug* from 0.72 to 0.82.

| Field | support | F1 regex | P / R pipeline | F1 pipeline |
|---|---|---|---|---|
| kue_einbaukueche | 170 | 0.88 | 0.94 / 0.89 | **0.92** |
| umf_ruhig | 129 | 0.18 | 0.95 / 0.88 | **0.92** |
| whg_hochwertiger_boden | 115 | 0.70 | 0.85 / 0.96 | **0.90** |
| geb_aufzug_unter_5og | 111 | 0.00 | 0.89 / 0.99 | **0.94** |
| whg_fussbodenheizung | 105 | 0.99 | 0.97 / 1.00 | **0.99** |
| whg_abstellraum | 98 | 0.70 | 0.76 / 0.87 | **0.81** |
| kue_geraete | 95 | 0.67 | 0.78 / 0.92 | **0.84** |
| bad_hochwertig | 88 | 0.00 | 0.64 / 0.94 | **0.76** |
| umf_gestaltet | 85 | 0.00 | 0.86 / 0.58 | **0.69** |
| swap | 81 | 1.00 | 1.00 / 1.00 | **1.00** |
| umf_parkplatz | 81 | 0.00 | 0.99 / 0.91 | **0.95** |
| geb_fahrradraum | 74 | 0.79 | 1.00 / 0.96 | **0.98** |
| whg_grosser_balkon | 72 | 0.00 | 0.73 / 0.67 | **0.70** |
| furnished | 67 | 0.90 | 0.90 / 0.93 | **0.91** |
| geb_zusatzraeume | 67 | 0.00 | 0.70 / 0.91 | **0.79** |
| bad_fussbodenheizung | 63 | 0.00 | 0.63 / 0.98 | **0.77** |
| geb_gute_instandhaltung | 63 | 0.00 | 0.57 / 0.25 | **0.35** |
| first_occupancy | 50 | 0.91 | 0.74 / 0.98 | **0.84** |
| whg_verschattung | 48 | 0.83 | 1.00 / 0.85 | **0.92** |
| whg_barrierearm | 43 | 0.00 | 0.98 / 0.93 | **0.95** |
| bad_separate_dusche | 42 | 0.50 | 0.70 / 0.62 | **0.66** |
| whg_waermeschutzfenster | 42 | 0.00 | 0.54 / 0.93 | **0.68** |
| bad_bodengleiche_dusche | 41 | 0.54 | 0.94 / 0.78 | **0.85** |
| bad_zweites_wc | 40 | 0.69 | 0.88 / 0.90 | **0.89** |
| temporary | 38 | 0.68 | 0.78 / 0.74 | **0.76** |
| geb_schwellenarm | 35 | 0.00 | 0.91 / 0.29 | **0.43** |
| geb_videosprechanlage | 29 | 0.96 | 1.00 / 1.00 | **1.00** |
| kue_ceran_induktion | 26 | 0.00 | 1.00 / 0.96 | **0.98** |
| comprehensive_modernisation | 23 | 0.00 | 0.85 / 0.74 | **0.79** |
| bad_wand_boden_hochwertig | 20 | 0.00 | 0.41 / 0.45 | **0.43** |
| bad_handtuchwaermer | 18 | 0.91 | 0.94 / 0.94 | **0.94** |
| geb_waermedaemmung_zusaetzlich | 18 | 0.00 | 0.62 / 0.56 | **0.59** |
| bad_wandhaengendes_wc | 17 | 0.00 | 1.00 / 0.88 | **0.94** |
| wbs_required | 16 | 0.82 | 0.73 / 1.00 | **0.84** |
| whg_grosser_wohnraum | 16 | 0.00 | 0.34 / 0.81 | **0.48** |
| kue_dunstabzug | 14 | 0.92 | 0.76 / 0.93 | **0.84** |
| umf_garten | 13 | 0.12 | 0.61 / 0.85 | **0.71** |
| whg_stuck | 13 | 0.92 | 0.93 / 1.00 | **0.96** |
| geb_repraesentativer_eingang | 11 | 0.00 | 0.43 / 0.91 | **0.59** |
| kue_hochwertiger_boden | 8 | 0.00 | 0.06 / 0.25 | **0.10** |
| senior_housing | 7 | 0.83 | 1.00 / 1.00 | **1.00** |
| whg_einbruchsicherung_tuer | 5 | 0.33 | 0.14 / 0.60 | **0.22** |
| wg_room | 3 | 0.40 | 1.00 / 1.00 | **1.00** |
| whg_kein_balkon | 3 | 1.00 | 1.00 / 1.00 | **1.00** |
| bad_gross | 1 | 0.00 | 0.06 / 1.00 | **0.12** |

## Known weaknesses and handling
- *whg_kein_balkon*: the 14B answered true when no balcony is mentioned → LLM ignored for this
  field; structured portal fields (ImmoScout y/n) and the regex rule are used.
- "false" answers are accepted only where listings state absence explicitly
  (`llm_extractor.EXPLICIT_FALSE_OK`); otherwise unknown, so intervals are not narrowed without
  evidence.
- Weak fields (*Bad Wand/Boden hochwertig*, *Wärmeschutzfenster*, *Bad > 8 m²*, *gute
  Instandhaltung*) got sharper definitions; the next nightly extraction re-runs every listing
  because answers are fingerprinted with the full prompt.

## Remaining steps
- Weak after re-extraction: *geb_gute_instandhaltung*, *geb_schwellenarm* (low recall);
  *bad_gross*, *kue_hochwertiger_boden* have too little support (1, 8) to judge.
- Human spot-check of 20 listings (project owner) to estimate the error of the reviewed silver
  standard itself.
