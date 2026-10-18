"""Explorer: filter and inspect individual listings (no personal data).

All columns stay available without horizontal scrolling: the table shows the pinned columns plus
one topic group at a time, a selected row opens a detail view with every column, and the card
view lists flats as compact tiles.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
from common import (
    CATEGORY_LABEL,
    PORTAL_LABEL,
    STATUS_LABEL,
    assessed,
    fmt_eur,
    listings,
    page,
)

from mietcheck.analysis.views import COLUMN_GROUPS, PINNED, VALUE_LABELS, Column, features_of

STATUS_ICON = {"likely_over": "🔴", "uncertain": "🟡", "likely_compliant": "🟢"}
ALL = "Alle Spalten"
CARDS_PER_PAGE = 12
TEXT_FILTER_COLUMNS = ["street", "plz", "ortsteil", "title"]

page("Explorer", "🔎")
st.title("Explorer")
data = assessed(listings())

# ---- filters --------------------------------------------------------------------------------
f1, f2, f3, f4 = st.columns(4)
portals = f1.multiselect("Portal", sorted(data["portal"].unique()), format_func=PORTAL_LABEL.get)
cats = f2.multiselect("Kategorie", list(CATEGORY_LABEL), format_func=CATEGORY_LABEL.get)
classes = f3.multiselect("Einordnung", list(STATUS_LABEL), format_func=STATUS_LABEL.get)
bezirk = f4.multiselect("Bezirk", sorted(data["bezirk"].dropna().unique()))
with st.expander("Weitere Filter"):
    g1, g2, g3 = st.columns(3)
    query = g1.text_input("Suche (Straße, PLZ, Ortsteil, Titel)")
    area = g2.slider("Fläche (m²)", 0, 250, (0, 250), 5)
    rooms = g3.slider("Zimmer", 1.0, 7.0, (1.0, 7.0), 0.5)
for column, chosen in (
    ("portal", portals),
    ("category", cats),
    ("prob_class", classes),
    ("bezirk", bezirk),
):
    if chosen:
        data = data[data[column].isin(chosen)]
if query:
    text = data[TEXT_FILTER_COLUMNS].fillna("").astype(str).agg(" ".join, axis=1)
    data = data[text.str.contains(query, case=False, regex=False)]
if area != (0, 250):
    data = data[data["area_m2"].between(area[0], area[1] if area[1] < 250 else 1e9)]
if rooms != (1.0, 7.0):
    data = data[data["rooms"].between(rooms[0], rooms[1] if rooms[1] < 7 else 1e9)]
data = data.sort_values("p_over_cap", ascending=False)


# ---- formatting helpers ---------------------------------------------------------------------
def display_frame(frame: pd.DataFrame, columns: list[Column]) -> pd.DataFrame:
    """Columns with labelled categorical values (status with icon, never colour alone)."""
    out = frame[[c.key for c in columns]].copy()
    for column in columns:
        labels = VALUE_LABELS.get(column.key)
        if column.kind == "status":
            out[column.key] = out[column.key].map(lambda v: f"{STATUS_ICON[v]} {STATUS_LABEL[v]}")
        elif labels:
            out[column.key] = out[column.key].map(lambda v, m=labels: m.get(v, v))
        elif column.kind == "date":
            out[column.key] = pd.to_datetime(out[column.key]).dt.tz_localize(None)
    return out


def column_config(column: Column):  # type: ignore[no-untyped-def]
    label = f"{column.label} ({column.unit})" if column.unit else column.label
    if column.kind == "link":
        return st.column_config.LinkColumn(label, display_text="öffnen", pinned=True)
    if column.kind == "percent":
        return st.column_config.ProgressColumn(
            label, min_value=0, max_value=1, format="percent", pinned=True
        )
    if column.kind in {"number", "money"}:
        return st.column_config.NumberColumn(label, format=f"%.{column.digits}f")
    if column.kind == "bool":
        return st.column_config.CheckboxColumn(label)
    if column.kind == "date":
        return st.column_config.DatetimeColumn(label, format="DD.MM.YYYY")
    return st.column_config.TextColumn(label, pinned=column in PINNED)


def value_text(column: Column, value: object) -> str:
    """One value for the detail view ('–' for unknown)."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):  # type: ignore[call-overload]
        return "–"
    labels = VALUE_LABELS.get(column.key)
    if labels:
        return labels.get(str(value), str(value))
    if column.kind == "bool":
        return "ja" if value else "nein"
    if column.kind == "money":
        return fmt_eur(float(value))  # type: ignore[arg-type]
    if column.kind == "percent":
        return f"{float(value):.0%}"  # type: ignore[arg-type]
    if column.kind == "number":
        text = f"{float(value):.{column.digits}f}".replace(".", ",")  # type: ignore[arg-type]
        return f"{text} {column.unit}".strip()
    if column.kind == "date":
        return f"{pd.Timestamp(value):%d.%m.%Y}"  # type: ignore[arg-type]
    return str(value)


def show_detail(row: pd.Series) -> None:
    """Every column of one flat, grouped like the table, plus its Orientierungshilfe features."""
    with st.container(border=True):
        status = row["prob_class"]
        st.markdown(
            f"#### {STATUS_ICON[status]} {row['title'] or 'Inserat'}\n"
            f"{STATUS_LABEL[status]} · P(über Grenze) **{row['p_over_cap']:.0%}** · "
            f"[Inserat öffnen]({row['url']})"
        )
        m1, m2, m3, m4 = st.columns(4)
        m1.metric(
            "Kaltmiete", fmt_eur(row["rent_cold"]), f"{row['eur_m2']:.2f} €/m²", delta_color="off"
        )
        m2.metric(
            "Vergleichsmiete (Median)",
            f"{row['ovm_p50']:.2f} €/m²",
            f"80 %: {row['ovm_p10']:.2f}–{row['ovm_p90']:.2f}",
            delta_color="off",
        )
        m3.metric("Mietpreisbremse (Median)", fmt_eur(1.1 * row["ovm_p50"] * row["area_m2"]))
        m4.metric("Überschreitung (Median)", fmt_eur(row["excess_p50"]) + " / Monat")
        groups = st.columns(len(COLUMN_GROUPS))
        for col, (name, columns) in zip(groups, COLUMN_GROUPS.items(), strict=True):
            col.markdown(f"**{name}**")
            col.markdown("\n".join(f"- {c.label}: {value_text(c, row[c.key])}" for c in columns))
        features = features_of(row)
        if features:
            plus = ", ".join(k for k, v in features.items() if v)
            minus = ", ".join(k for k, v in features.items() if not v)
            st.caption(f"Erkannte Merkmale: {plus or '–'} · ausdrücklich nicht: {minus or '–'}")


# ---- views ----------------------------------------------------------------------------------
top = st.columns([2, 3, 1])
top[0].caption(f"**{len(data):,}** Wohnungen · sortiert nach P(über Grenze)".replace(",", "."))
view = top[1].segmented_control(
    "Ansicht", ["Tabelle", "Karten"], default="Tabelle", label_visibility="collapsed"
)
top[2].download_button(
    "CSV",
    data[[c.key for c in PINNED] + [c.key for g in COLUMN_GROUPS.values() for c in g]].to_csv(
        index=False
    ),
    "mietcheck_explorer.csv",
    "text/csv",
    width="stretch",
)

if view == "Karten":
    pages = max(1, -(-len(data) // CARDS_PER_PAGE))
    number = st.number_input("Seite", 1, pages, 1, help=f"{pages} Seiten") if pages > 1 else 1
    chunk = data.iloc[(number - 1) * CARDS_PER_PAGE : number * CARDS_PER_PAGE]
    grid = st.columns(3)
    for i, (_, row) in enumerate(chunk.iterrows()):
        with grid[i % 3].container(border=True):
            st.markdown(
                f"**{STATUS_ICON[row['prob_class']]} {row['bezirk'] or '–'}** · "
                f"{row['ortsteil'] or ''}  \n"
                f"{row['area_m2']:.0f} m² · {row['rooms']:g} Zi. · "
                f"{CATEGORY_LABEL.get(row['category'], row['category'])}"
            )
            st.progress(float(row["p_over_cap"]), f"P(über Grenze) {row['p_over_cap']:.0%}")
            st.markdown(
                f"{fmt_eur(row['rent_cold'])} kalt · **{row['ratio_p50']:.2f}×** "
                f"Vergleichsmiete  \n[{PORTAL_LABEL.get(row['portal'], row['portal'])}]"
                f"({row['url']})"
            )
            if st.button("Details", key=f"card-{row['portal']}-{row['listing_id']}"):
                st.session_state["explorer_detail"] = (row["portal"], row["listing_id"])
    chosen = st.session_state.get("explorer_detail")
    if chosen:
        match = data[(data["portal"] == chosen[0]) & (data["listing_id"] == chosen[1])]
        if len(match):
            show_detail(match.iloc[0])
else:
    group = st.segmented_control(
        "Spaltengruppe",
        [*COLUMN_GROUPS, ALL],
        default="Miete",
        help="Die ersten Spalten bleiben immer sichtbar; die Gruppe wählt den Rest.",
    )
    shown = PINNED + (
        [c for g in COLUMN_GROUPS.values() for c in g]
        if group == ALL
        else COLUMN_GROUPS[group or "Miete"]
    )
    event = st.dataframe(
        display_frame(data, shown),
        column_config={c.key: column_config(c) for c in shown},
        hide_index=True,
        width="stretch",
        height=460,
        on_select="rerun",
        selection_mode="single-row",
        key="explorer_table",
    )
    st.caption("Zeile anklicken für alle Angaben zur Wohnung.")
    rows = event.selection.rows if event else []
    if rows:
        show_detail(data.iloc[rows[0]])
