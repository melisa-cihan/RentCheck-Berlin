# Feature extraction – evaluation (preliminary, 2026-10-17)

**Setup.** 300 listings (150 ImmoScout, 150 Kleinanzeigen, descriptions ≥ 600 characters,
seed 42). Reference: *silver standard* from Qwen2.5-72B-Instruct-AWQ with a short prompt that
asks only the 14 labelled questions (`mietcheck.labels.silver`). Evaluated: regex baseline and
Qwen2.5-14B-Instruct-AWQ with the full 86-field extraction prompt. Positive class = feature
explicitly present. 294 listings had an answer from both models.

| Field | support | regex P / R | LLM-14B P / R | F1 regex | F1 LLM |
|---|---|---|---|---|---|
| swap | 78 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 | 1.00 |
| wbs_required | 18 | 0.78 / 1.00 | 0.95 / 1.00 | 0.88 | 0.97 |
| whg_fussbodenheizung | 104 | 1.00 / 0.98 | 0.92 / 1.00 | 0.99 | 0.96 |
| bad_zweites_wc | 30 | 1.00 / 0.63 | 0.96 / 0.80 | 0.78 | 0.87 |
| furnished | 71 | 0.89 / 0.83 | 0.95 / 0.79 | 0.86 | 0.86 |
| wg_room | 4 | 0.50 / 0.25 | 1.00 / 0.75 | 0.33 | 0.86 |
| whg_kein_balkon | 4 | 1.00 / 0.75 | 1.00 / 0.75 | 0.86 | 0.86 |
| temporary | 43 | 0.88 / 0.49 | 0.94 / 0.74 | 0.63 | 0.83 |
| kue_einbaukueche | 172 | 0.99 / 0.78 | 1.00 / 0.66 | 0.87 | 0.80 |
| whg_stuck | 14 | 1.00 / 0.79 | 0.77 / 0.71 | 0.88 | 0.74 |
| first_occupancy | 61 | 0.95 / 0.69 | 0.59 / 0.95 | 0.80 | 0.72 |
| whg_hochwertiger_boden | 152 | 1.00 / 0.40 | 0.95 / 0.57 | 0.57 | 0.71 |
| comprehensive_modernisation | 53 | – / 0.00 | 0.44 / 0.87 | 0.00 | 0.59 |
| bad_separate_dusche | 42 | 0.93 / 0.31 | 0.35 / 0.62 | 0.46 | 0.45 |

## Review of disagreements (first pass)

Both references make systematic errors, so these numbers are **not final**:

- **14B over-interprets:** "Neubau" → Erstbezug and comprehensive modernisation; any shower
  → "Wanne und separate Dusche".
- **14B misses explicit mentions** with the long 86-field prompt (e.g. "…Balkon, Einbauküche…"
  → null; "Parkett" → null).
- **72B is too generous:** "große/offene Küche" counted as Einbauküche; "Laminat" counted as
  hochwertiger Boden (the Orientierungshilfe lists Parkett, Natur-/Kunststein, Fliesen).

## Next steps

1. Sharpen both prompts with the Orientierungshilfe definitions (Neubau ≠ Erstbezug ≠
   Kernsanierung; Laminat ≠ hochwertiger Boden; Küche ≠ Einbauküche).
2. Split the 14B prompt per feature group (5 shorter prompts) to recover recall.
3. Adjudicate all disagreements → `labels_reviewed.csv` (reviewed silver standard).
4. Human spot-check of ~20 listings to estimate the quality of the reviewed labels.
