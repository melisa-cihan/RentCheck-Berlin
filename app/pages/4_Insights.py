"""Insights: where and for which flats overpricing is concentrated."""

from __future__ import annotations

import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import CATEGORICAL, CATEGORY_LABEL, PORTAL_LABEL, ROOT, assessed, listings, page

GRID = "rgba(128,128,128,0.2)"
MIN_GROUP = 15

page("Insights", "📊")
st.title("Insights")
flats = assessed(listings())
regular = flats[flats["category"] == "regular"]


def share_bars(frame: pd.DataFrame, by: str, labels: dict[str, str] | None, title: str) -> None:
    grouped = (
        frame.groupby(by)
        .agg(
            n=("listing_id", "size"),
            share=("prob_class", lambda s: (s == "likely_over").mean()),
            ratio=("ratio_p50", "median"),
        )
        .query("n >= @MIN_GROUP")
        .sort_values("share")
    )
    names = [labels.get(i, i) if labels else str(i) for i in grouped.index]
    fig = go.Figure(
        go.Bar(
            y=names,
            x=grouped["share"] * 100,
            orientation="h",
            marker_color=CATEGORICAL[0],
            customdata=grouped[["n", "ratio"]].to_numpy(),
            hovertemplate="%{y}: %{x:.0f} % · Median %{customdata[1]:.2f}× · "
            "%{customdata[0]} Wohnungen<extra></extra>",
            text=[f"{s:.0%}" for s in grouped["share"]],
            textposition="outside",
        )
    )
    fig.update_layout(
        title=title,
        height=90 + 38 * len(grouped),
        margin={"l": 0, "r": 40, "t": 40, "b": 0},
        xaxis={
            "title": "Anteil wahrscheinlich über Grenze (%)",
            "range": [0, 105],
            "gridcolor": GRID,
        },
    )
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Gruppen mit mindestens {MIN_GROUP} Wohnungen.")


c1, c2 = st.columns(2)
with c1:
    share_bars(flats, "category", CATEGORY_LABEL, "Möbliert vs. regulär (Schlupfloch Möblierung)")
with c2:
    share_bars(regular, "portal", PORTAL_LABEL, "Portal (nur reguläre Wohnungen)")

c3, c4 = st.columns(2)
with c3:
    regular = regular.assign(
        landlord=regular["landlord_type"].map(
            {"private": "privat", "commercial": "gewerblich", "public": "landeseigen"}
        )
    )
    share_bars(regular, "landlord", None, "Vermietertyp (reguläre Wohnungen)")
with c4:
    sizes = pd.cut(
        regular["area_m2"],
        [0, 40, 60, 80, 100, 1000],
        labels=["< 40 m²", "40–60 m²", "60–80 m²", "80–100 m²", "≥ 100 m²"],
    )
    share_bars(regular.assign(size=sizes.astype(str)), "size", None, "Wohnungsgröße")

st.subheader("Verteilung: Angebotsmiete im Verhältnis zur Vergleichsmiete")
hist = go.Figure()
for i, cat in enumerate(["regular", "furnished"]):
    values = flats.loc[flats["category"] == cat, "ratio_p50"].clip(upper=4)
    hist.add_histogram(
        x=values,
        name=CATEGORY_LABEL[cat],
        nbinsx=60,
        opacity=0.75,
        marker={"color": CATEGORICAL[i], "line": {"width": 1, "color": "white"}},
        hovertemplate="%{x:.2f}×: %{y} Wohnungen<extra>" + CATEGORY_LABEL[cat] + "</extra>",
    )
hist.add_vline(
    x=1.1,
    line_dash="dash",
    line_color="#52514e",
    annotation_text="Mietpreisbremse 1,1×",
    annotation_position="top right",
)
hist.add_vline(
    x=1.5,
    line_dash="dot",
    line_color="#52514e",
    annotation_text="Wucher-Schwelle 1,5×",
    annotation_position="top right",
)
hist.update_layout(
    barmode="overlay",
    height=360,
    margin={"l": 0, "r": 0, "t": 30, "b": 0},
    xaxis={"title": "Miete / ortsübliche Vergleichsmiete (Median-Schätzung)"},
    yaxis={"title": "Wohnungen", "gridcolor": GRID},
    legend={"orientation": "h", "y": 1.12},
)
st.plotly_chart(hist, width="stretch")
st.caption(
    "Werte über 4× sind bei 4× zusammengefasst. Wucher-Schwelle nur als Preisgrenze; "
    "Mietwucher (§ 291 StGB) setzt zusätzlich die Ausnutzung einer Zwangslage voraus."
)

st.subheader("Angebotsmieten damals und heute")
history_path = ROOT / "data" / "processed" / "rent_history.json"
if history_path.exists():
    rent_history = json.loads(history_path.read_text(encoding="utf-8"))
    years = pd.DataFrame(rent_history["yearly"])
    base = years.set_index("year").loc[rent_history["base_year"], "median"]
    now = years["median"].iloc[-1]
    st.caption(
        f"Median der Angebots-Kaltmiete auf ImmoScout24: {base:.2f} €/m² "
        f"({rent_history['base_year']}) → {now:.2f} €/m² heute ({now / base - 1:+.0%}); "
        "historische Werte aus archivierten Suchseiten (Wayback Machine)."
    )
    h1, h2 = st.columns([2, 3])
    trend = go.Figure(
        go.Scatter(
            x=years["year"],
            y=years["median"],
            mode="markers+lines",
            marker={"size": 9, "color": CATEGORICAL[0]},
            error_y={
                "type": "data",
                "symmetric": False,
                "array": years["p75"] - years["median"],
                "arrayminus": years["median"] - years["p25"],
                "color": CATEGORICAL[0],
            },
            hovertemplate="%{x}: %{y:.2f} €/m²<extra></extra>",
        )
    )
    trend.update_layout(
        height=320,
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
        xaxis={"type": "category"},
        yaxis={
            "title": "€/m² (Median, 25.–75. Perzentil)",
            "gridcolor": GRID,
            "rangemode": "tozero",
        },
    )
    h1.plotly_chart(trend, width="stretch")
    districts = pd.DataFrame(rent_history["bezirke"]).iloc[::-1]
    dumbbell = go.Figure()
    for column, label, color in (
        ("then", rent_history["base_year"], CATEGORICAL[0]),
        ("now", "heute", CATEGORICAL[1]),
    ):
        dumbbell.add_scatter(
            x=districts[column],
            y=districts["bezirk"],
            mode="markers",
            name=label,
            marker={"size": 11, "color": color},
            hovertemplate="%{y}: %{x:.2f} €/m²<extra>" + label + "</extra>",
        )
    dumbbell.update_layout(
        height=360,
        margin={"l": 0, "r": 0, "t": 10, "b": 0},
        xaxis={"title": "Median €/m²", "gridcolor": GRID, "rangemode": "tozero"},
        legend={"orientation": "h", "y": -0.2},
    )
    h2.plotly_chart(dumbbell, width="stretch")
else:
    st.info("Mietverlauf fehlt – `make history` ausführen.")

st.subheader("Was treibt die Überschreitung?")
model_path = ROOT / "data" / "processed" / "model.json"
if not model_path.exists():
    st.info("Modellbericht fehlt – `make model` ausführen.")
    st.stop()
report = json.loads(model_path.read_text(encoding="utf-8"))
st.caption(
    f"Gradient Boosting für {report['target'].lower()} bei {report['n']} regulären Wohnungen; "
    "räumliche Kreuzvalidierung nach Bezirk, Einflüsse als SHAP-Werte (Verhältnispunkte)."
)
m1, m2 = st.columns([2, 3])
cv = pd.DataFrame(report["cv"]).pivot(index="model", columns="cv", values="r2").round(2)
m1.dataframe(cv, width="stretch")
importance = pd.DataFrame(report["importance"]).head(10).iloc[::-1]
bars = go.Figure(
    go.Bar(
        y=importance["label"],
        x=importance["mean_abs_shap"],
        orientation="h",
        marker_color=CATEGORICAL[0],
        hovertemplate="%{y}: %{x:.3f}<extra></extra>",
    )
)
bars.update_layout(
    height=340,
    margin={"l": 0, "r": 0, "t": 10, "b": 0},
    xaxis={"title": "mittlerer |SHAP|", "gridcolor": GRID},
)
m2.plotly_chart(bars, width="stretch")
effect_cols = st.columns(3)
for i, effect in enumerate(report["effects"]):
    groups = pd.DataFrame(effect["groups"])
    fig = go.Figure(
        go.Bar(
            y=groups["group"],
            x=groups["mean_shap"],
            orientation="h",
            marker_color=[
                CATEGORICAL[1] if v >= 0 else CATEGORICAL[0] for v in groups["mean_shap"]
            ],
            hovertemplate="%{y}: %{x:+.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        title=effect["label"],
        height=80 + 26 * len(groups),
        margin={"l": 0, "r": 0, "t": 40, "b": 0},
        yaxis={"autorange": "reversed"},
        xaxis={"zeroline": True, "gridcolor": GRID},
    )
    effect_cols[i % 3].plotly_chart(fig, width="stretch")
st.caption("Orange = erhöht das Verhältnis Miete/Vergleichsmiete, blau = senkt es.")
