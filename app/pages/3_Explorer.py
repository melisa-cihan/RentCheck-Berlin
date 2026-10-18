"""Explorer: filter and inspect individual listings (no personal data)."""

from __future__ import annotations

import streamlit as st
from common import CATEGORY_LABEL, PORTAL_LABEL, STATUS_LABEL, assessed, listings, page

page("Explorer", "🔎")
st.title("Explorer")
data = assessed(listings())
f1, f2, f3, f4 = st.columns(4)
portals = f1.multiselect("Portal", sorted(data["portal"].unique()), format_func=PORTAL_LABEL.get)
cats = f2.multiselect("Kategorie", list(CATEGORY_LABEL), format_func=CATEGORY_LABEL.get)
classes = f3.multiselect("Einordnung", list(STATUS_LABEL), format_func=STATUS_LABEL.get)
bezirk = f4.multiselect("Bezirk", sorted(data["bezirk"].dropna().unique()))
for column, chosen in (
    ("portal", portals),
    ("category", cats),
    ("prob_class", classes),
    ("bezirk", bezirk),
):
    if chosen:
        data = data[data[column].isin(chosen)]
st.caption(f"{len(data)} Wohnungen")
view = data.assign(
    Einordnung=data["prob_class"].map(STATUS_LABEL),
    Spanne=data["ovm_low"].round(2).astype(str) + " – " + data["ovm_high"].round(2).astype(str),
)[
    [
        "url",
        "portal",
        "bezirk",
        "area_m2",
        "rooms",
        "year_built",
        "rent_cold",
        "eur_m2",
        "ovm_p50",
        "Spanne",
        "ratio_p50",
        "p_over_cap",
        "excess_p50",
        "Einordnung",
        "n_features_known",
        "wohnlage",
        "geo_precision",
        "category",
    ]
]
st.dataframe(
    view.sort_values("p_over_cap", ascending=False),
    column_config={
        "url": st.column_config.LinkColumn("Inserat", display_text="öffnen"),
        "eur_m2": st.column_config.NumberColumn("€/m²", format="%.2f"),
        "ovm_p50": st.column_config.NumberColumn("Vergleichsmiete €/m² (Median)", format="%.2f"),
        "Spanne": "Vergleichsmiete strikt €/m²",
        "ratio_p50": st.column_config.NumberColumn("Miete / Vergleichsmiete", format="%.2f"),
        "p_over_cap": st.column_config.ProgressColumn(
            "P(über Grenze)", min_value=0, max_value=1, format="%.2f"
        ),
        "excess_p50": st.column_config.NumberColumn("Überschreitung €/Monat", format="%.0f"),
        "n_features_known": "bekannte Merkmale",
    },
    hide_index=True,
    width="stretch",
)
