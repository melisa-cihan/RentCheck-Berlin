"""Map: share of likely overpriced flats per LOR Bezirksregion."""

from __future__ import annotations

import pydeck as pdk
import streamlit as st
from common import BLUE_RAMP, CATEGORY_LABEL, assessed, bezirksregionen, listings, page

MIN_FLATS = 8

page("Karte", "🗺️")
st.title("Karte: Überschreitungen nach Bezirksregion")

data = assessed(listings())
f1, f2 = st.columns(2)
categories = f1.multiselect(
    "Kategorie", list(CATEGORY_LABEL), default=["regular"], format_func=CATEGORY_LABEL.get
)
measure = f2.radio(
    "Kennzahl",
    ["Anteil wahrscheinlich über Grenze", "Median Miete / Vergleichsmiete"],
    horizontal=True,
)
data = data[data["category"].isin(categories)]

grouped = data.groupby("bzr_id").agg(
    n=("listing_id", "size"),
    share=("prob_class", lambda s: (s == "likely_over").mean()),
    ratio=("ratio_p50", "median"),
)
value_col = "share" if measure.startswith("Anteil") else "ratio"
lo, hi = (0.0, 1.0) if value_col == "share" else (1.0, 2.0)

geo = bezirksregionen()
for feature in geo["features"]:
    props = feature["properties"]
    row = grouped.loc[props["bzr_id"]] if props["bzr_id"] in grouped.index else None
    if row is None or row["n"] < MIN_FLATS:
        props.update(fill=[200, 200, 200, 80], label=f"{props['bzr_name']}: zu wenige Daten")
        continue
    t = min(max((row[value_col] - lo) / (hi - lo), 0), 1)
    hexcolor = BLUE_RAMP[round(t * (len(BLUE_RAMP) - 1))]
    props["fill"] = [int(hexcolor[i : i + 2], 16) for i in (1, 3, 5)] + [190]
    props["label"] = (
        f"{props['bzr_name']}: {row['share']:.0%} über Grenze · Median {row['ratio']:.2f}× "
        f"Vergleichsmiete · {int(row['n'])} Wohnungen"
    )

st.pydeck_chart(
    pdk.Deck(
        layers=[
            pdk.Layer(
                "GeoJsonLayer",
                geo,
                get_fill_color="properties.fill",
                get_line_color=[255, 255, 255],
                line_width_min_pixels=1,
                pickable=True,
                auto_highlight=True,
            )
        ],
        initial_view_state=pdk.ViewState(latitude=52.51, longitude=13.40, zoom=9.6),
        tooltip={"text": "{label}"},
        map_style=None,
    )
)
legend = "0 % → 100 %" if value_col == "share" else "1,0× → 2,0×"
st.caption(
    f"Hell → dunkel: {legend}. Grau: weniger als {MIN_FLATS} bewertbare Wohnungen. "
    "Bezirksregionen nach LOR 2021."
)

st.subheader("Tabelle")
table = grouped[grouped["n"] >= MIN_FLATS].sort_values(value_col, ascending=False)
st.dataframe(
    table.rename(
        columns={
            "n": "Wohnungen",
            "share": "Anteil über Grenze",
            "ratio": "Median Miete/Vergleichsmiete",
        }
    ),
    column_config={
        "Anteil über Grenze": st.column_config.ProgressColumn(
            format="%.0f%%", min_value=0, max_value=1
        )
    },
    width="stretch",
)
