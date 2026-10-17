"""Labelling tool: ``streamlit run app/labeling.py``.

Shows one listing at a time; you mark each field as Ja / Nein / nicht erwähnt based only on
the text. Labels are saved after every listing to ``data/labels/labels_<annotator>.csv``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from mietcheck.labels.schema import LABEL_FIELDS, YEAR_FIELD, read_labels, write_labels

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "labels" / "sample.parquet"
OPTIONS = ["nicht erwähnt", "ja", "nein"]
STORED = {"nicht erwähnt": "", "ja": "ja", "nein": "nein"}

st.set_page_config(page_title="MietCheck – Labelling", layout="wide")
st.title("Labelling – Merkmale aus Anzeigentexten")

if not SAMPLE.exists():
    st.error("Keine Stichprobe gefunden. Erst `mietcheck labels sample` ausführen.")
    st.stop()

sample = pd.read_parquet(SAMPLE)
annotator = st.sidebar.text_input("Annotator", value="melisa").strip().lower() or "melisa"
labels_path = ROOT / "data" / "labels" / f"labels_{annotator}.csv"
labels = read_labels(labels_path)
done = sum((r.portal, r.listing_id) in labels for r in sample.itertuples())
st.sidebar.progress(done / len(sample), text=f"{done} / {len(sample)} gelabelt")
st.sidebar.markdown(
    "**Regeln**\n- Nur was im Text steht.\n- *ja* = ausdrücklich genannt.\n"
    "- *nein* = ausdrücklich ausgeschlossen (z. B. „ohne Balkon“).\n"
    "- sonst *nicht erwähnt*.\n- Im Zweifel *nicht erwähnt*."
)

open_rows = [i for i, r in enumerate(sample.itertuples()) if (r.portal, r.listing_id) not in labels]
default = open_rows[0] if open_rows else 0
index = st.sidebar.number_input("Anzeige Nr.", 0, len(sample) - 1, default)
row = sample.iloc[int(index)]
key = (row.portal, row.listing_id)
existing = labels.get(key, {})

left, right = st.columns([3, 2])
with left:
    st.caption(f"{row.portal} · {row.listing_id}")
    st.subheader(row.title)
    st.text_area("Beschreibung", row.description, height=600, disabled=True)
with right, st.form(key=f"form-{index}"):
    values = {}
    for field, question in LABEL_FIELDS.items():
        current = {"ja": 1, "nein": 2}.get(existing.get(field, ""), 0)
        values[field] = st.radio(question, OPTIONS, index=current, horizontal=True, key=field)
    year = st.text_input("Baujahr (falls genannt)", value=existing.get(YEAR_FIELD, ""))
    if st.form_submit_button("Speichern & weiter", type="primary"):
        labels[key] = {
            "portal": row.portal,
            "listing_id": row.listing_id,
            "annotator": annotator,
            "labelled_at": datetime.now(UTC).isoformat(timespec="seconds"),
            **{f: STORED[v] for f, v in values.items()},
            YEAR_FIELD: year.strip(),
        }
        write_labels(labels_path, labels)
        st.rerun()
