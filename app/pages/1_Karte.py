"""Map: share of likely overpriced flats per Bezirk or LOR Bezirksregion."""

from __future__ import annotations

import copy

import pydeck as pdk
import streamlit as st
from common import BLUE_RAMP, CATEGORY_LABEL, MAP_LEVELS, assessed, boundaries, listings, page

MIN_FLATS = 8

page("Karte", "🗺️")
st.title("Karte: Überschreitungen nach Gebiet")

data = assessed(listings())
f0, f1, f2 = st.columns([1, 1, 2])
level = f0.radio(
    "Ebene",
    list(MAP_LEVELS),
    help="Feinere Ebenen füllen sich mit wachsender "
    "Datenmenge; Gebiete mit zu wenigen Wohnungen bleiben grau.",
)
filename, id_prop, name_prop, column = MAP_LEVELS[level]
categories = f1.multiselect(
    "Kategorie", list(CATEGORY_LABEL), default=["regular"], format_func=CATEGORY_LABEL.get
)
measure = f2.radio(
    "Kennzahl",
    ["Anteil wahrscheinlich über Grenze", "Median Miete / Vergleichsmiete"],
    horizontal=True,
)
data = data[data["category"].isin(categories)]

grouped = data.groupby(column).agg(
    n=("listing_id", "size"),
    share=("prob_class", lambda s: (s == "likely_over").mean()),
    ratio=("ratio_p50", "median"),
)
value_col = "share" if measure.startswith("Anteil") else "ratio"
lo, hi = (0.0, 1.0) if value_col == "share" else (1.0, 2.0)

geo = copy.deepcopy(boundaries(filename))
covered = 0
for feature in geo["features"]:
    props = feature["properties"]
    key, name = props[id_prop], props[name_prop]
    row = grouped.loc[key] if key in grouped.index else None
    if row is None or row["n"] < MIN_FLATS:
        n = 0 if row is None else int(row["n"])
        props.update(fill=[200, 200, 200, 80], label=f"{name}: zu wenige Daten ({n} Wohnungen)")
        continue
    covered += 1
    t = min(max((row[value_col] - lo) / (hi - lo), 0), 1)
    hexcolor = BLUE_RAMP[round(t * (len(BLUE_RAMP) - 1))]
    props["fill"] = [int(hexcolor[i : i + 2], 16) for i in (1, 3, 5)] + [190]
    props["label"] = (
        f"{name}: {row['share']:.0%} über Grenze · Median {row['ratio']:.2f}× "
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
    f"Hell → dunkel: {legend}. {covered} von {len(geo['features'])} Gebieten mit "
    f"mindestens {MIN_FLATS} bewertbaren Wohnungen; übrige grau. Grenzen: Geoportal Berlin "
    "(dl-de/zero-2-0); LOR: Amt für Statistik Berlin-Brandenburg (CC BY 3.0 DE)."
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
