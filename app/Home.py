"""MietCheck Berlin – overview. Run: ``streamlit run app/Home.py``."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st
from common import CATEGORY_LABEL, STATUS, STATUS_LABEL, assessed, fmt_eur, listings, page

page("Überblick")
st.title("MietCheck Berlin")
st.caption(
    "Wie weit liegen Berliner Angebotsmieten über der Mietpreisbremse? "
    "Berliner Mietspiegel 2026 · eigene Erhebung · keine Rechtsberatung."
)

data = listings()
flats = assessed(data)
regular = flats[flats["category"] == "regular"]
share_over = (regular["prob_class"] == "likely_over").mean()
days = (data["last_seen"].max() - data["first_seen"].min()).days + 1

c1, c2, c3, c4 = st.columns(4)
c1.metric(
    "Erfasste Inserate",
    f"{len(data):,}".replace(",", "."),
    f"{data['dup_cluster'].nunique():,} Wohnungen".replace(",", "."),
    delta_color="off",
)
c2.metric("Bewertbare reguläre Wohnungen", f"{len(regular):,}".replace(",", "."))
c3.metric("Wahrscheinlich über Mietpreisbremse", f"{share_over:.0%}")
c4.metric(
    "Median-Überschreitung",
    fmt_eur(regular.loc[regular["prob_class"] == "likely_over", "excess_p50"].median())
    + " / Monat",
)
st.caption(f"Erhebungszeitraum: {days} Tage · Stand {data['last_seen'].max():%d.%m.%Y %H:%M}")

st.subheader("Einordnung nach Kategorie")
st.caption(
    "Anteil der Wohnungen je Klasse. Möblierte und befristete Angebote getrennt, "
    "weil dort Zuschläge bzw. Ausnahmen gelten können."
)
fig = go.Figure()
order = ["regular", "furnished", "temporary"]
for cls in ["likely_over", "uncertain", "likely_compliant"]:
    shares = [(flats[flats["category"] == c]["prob_class"] == cls).mean() * 100 for c in order]
    counts = [int((flats[flats["category"] == c]["prob_class"] == cls).sum()) for c in order]
    fig.add_bar(
        y=[CATEGORY_LABEL[c] for c in order],
        x=shares,
        orientation="h",
        name=STATUS_LABEL[cls],
        marker={"color": STATUS[cls], "line": {"width": 2, "color": "rgba(0,0,0,0)"}},
        customdata=counts,
        hovertemplate="%{y}: %{x:.0f} % (%{customdata} Wohnungen)<extra>"
        + STATUS_LABEL[cls]
        + "</extra>",
    )
fig.update_layout(
    barmode="stack",
    height=260,
    margin={"l": 0, "r": 0, "t": 10, "b": 0},
    xaxis={"title": "Anteil in %", "range": [0, 100], "gridcolor": "rgba(128,128,128,0.2)"},
    legend={"orientation": "h", "y": -0.35},
    bargap=0.35,
)
st.plotly_chart(fig, width="stretch")

st.subheader("Neue Inserate pro Tag")
per_day = data.groupby(data["first_seen"].dt.date)["dup_cluster"].nunique()
day_fig = go.Figure(
    go.Bar(
        x=per_day.index,
        y=per_day.values,
        marker_color="#2a78d6",
        hovertemplate="%{x}: %{y} neue Wohnungen<extra></extra>",
    )
)
day_fig.update_layout(
    height=220,
    margin={"l": 0, "r": 0, "t": 10, "b": 0},
    yaxis={"title": "Wohnungen", "gridcolor": "rgba(128,128,128,0.2)"},
)
st.plotly_chart(day_fig, width="stretch")
st.caption("Tag 1 enthält den gesamten Bestand zum Start der Erhebung.")

with st.expander("Datenqualität"):
    q1, q2 = st.columns(2)
    q1.write("**Genauigkeit der Lagezuordnung**")
    q1.dataframe(
        data["geo_precision"].value_counts(normalize=True).mul(100).round(1).rename("Anteil %"),
        width="stretch",
    )
    q2.write("**Ausgeschlossen**")
    q2.dataframe(data["exclusion_reason"].value_counts().rename("Inserate"), width="stretch")
