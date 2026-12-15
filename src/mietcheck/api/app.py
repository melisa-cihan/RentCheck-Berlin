"""JSON API for the Next.js front end (``web/``). Run: ``uvicorn mietcheck.api.app:app``.

Every number comes from :mod:`mietcheck.analysis.views` and
:mod:`mietcheck.analysis.rent_check`, the same code the Streamlit app uses. Labels are translated
to English on the way out (:mod:`mietcheck.api.english`).
"""

from __future__ import annotations

import copy
import json
import math
from dataclasses import asdict
from typing import Annotated, Any, Literal

import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from mietcheck.analysis.rent_check import RentCheckInput, check_rent
from mietcheck.analysis.views import (
    CATEGORIES,
    CATEGORY_LABEL,
    COLUMN_GROUPS,
    EXCLUSION_LABEL,
    PINNED,
    PORTAL_LABEL,
    PROB_CLASSES,
    STATUS_LABEL,
    STATUS_SHORT,
    VALUE_LABELS,
    all_columns,
    class_shares,
    features_of,
    group_stats,
    new_per_day,
    summary,
)
from mietcheck.api.english import DATA_LABELS, FEATURE_TEXT, english
from mietcheck.api.store import DataStore
from mietcheck.settings import PROJECT_ROOT, get_settings

MIN_MAP_FLATS = 8
MIN_GROUP = 15
MAX_PAGE_SIZE = 200
SORTABLE = {c.key for c in all_columns()} - {"url"}
TEXT_SEARCH = ["street", "plz", "ortsteil", "title"]
MAP_LEVELS = {
    "bezirk": ("bezirke.geojson", "namgem", "namgem", "bezirk"),
    "bezirksregion": ("lor_bezirksregionen.geojson", "bzr_id", "bzr_name", "bzr_id"),
}
SIZE_BINS = [0, 40, 60, 80, 100, 1000]
SIZE_LABELS = ["< 40 m²", "40–60 m²", "60–80 m²", "80–100 m²", "≥ 100 m²"]
HIST_BINS = np.round(np.arange(0.0, 4.01, 0.1), 2)

VALUE_LABELS_EN: dict[str, dict[str, str]] = {**english(VALUE_LABELS), **DATA_LABELS}

store = DataStore(get_settings())
app = FastAPI(title="RentCheck Berlin API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"])


def _clean(value: Any) -> Any:
    """JSON-safe scalar (NaN/NaT → null, numpy → Python, timestamps → ISO)."""
    if value is None or value is pd.NaT:
        return None
    if isinstance(value, float | np.floating):
        return None if math.isnan(value) else float(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    return value


def _records(frame: pd.DataFrame, keys: list[str]) -> list[dict[str, Any]]:
    return [
        {k: _clean(v) for k, v in zip(keys, row, strict=True)}
        for row in frame[keys].itertuples(index=False, name=None)
    ]


def _stats_records(stats: pd.DataFrame, labels: dict[str, str] | None = None) -> list[Any]:
    return [
        {
            "key": str(key),
            "label": english(labels.get(str(key), str(key))) if labels else str(key),
            "n": int(row["n"]),
            "share": _clean(row["share"]),
            "ratio": _clean(row["ratio"]),
        }
        for key, row in stats.iterrows()
    ]


@app.get("/api/meta")
def meta() -> dict[str, Any]:
    """Labels, column groups and filter options for the front end."""
    flats = store.flats()
    labels = {
        "status": [
            {"key": k, "label": STATUS_LABEL[k], "short": STATUS_SHORT[k]} for k in PROB_CLASSES
        ],
        "categories": [{"key": k, "label": CATEGORY_LABEL[k]} for k in CATEGORIES],
        "portals": [
            {"key": k, "label": PORTAL_LABEL.get(k, k)} for k in sorted(flats["portal"].unique())
        ],
        "bezirke": sorted(flats["bezirk"].dropna().unique().tolist()),
        "pinned": [asdict(c) for c in PINNED],
        "groups": {name: [asdict(c) for c in cols] for name, cols in COLUMN_GROUPS.items()},
    }
    return {
        **english(labels),
        "value_labels": VALUE_LABELS_EN,
        "data_source": store.settings.data_source,
    }


@app.get("/api/summary")
def get_summary() -> dict[str, Any]:
    """Headline numbers, class shares per category and new flats per day."""
    listings = store.listings()
    shares = class_shares(store.flats())
    per_day = new_per_day(listings)
    precision = listings["geo_precision"].value_counts(normalize=True)
    excluded = listings["exclusion_reason"].value_counts()
    return {
        **summary(listings),
        "categories": [
            {
                "key": cat,
                "label": english(CATEGORY_LABEL[cat]),
                "n": {c: _clean(shares.loc[cat, ("n", c)]) for c in PROB_CLASSES},
                "share": {c: _clean(shares.loc[cat, ("share", c)]) for c in PROB_CLASSES},
            }
            for cat in CATEGORIES
        ],
        "per_day": [{"date": str(d), "n": int(n)} for d, n in per_day.items()],
        "geo_precision": {str(k): float(v) for k, v in precision.items()},
        "collection": _optional_report("collection.json"),
        "excluded": {
            english(EXCLUSION_LABEL.get(str(k), str(k))): int(v) for k, v in excluded.items()
        },
    }


ListParam = Annotated[list[str], Query()]


def filtered_flats(
    portal: ListParam = [],  # noqa: B006  (FastAPI query lists)
    category: ListParam = [],  # noqa: B006
    status: ListParam = [],  # noqa: B006
    bezirk: ListParam = [],  # noqa: B006
    q: str | None = None,
    area_min: float | None = None,
    area_max: float | None = None,
    rooms_min: float | None = None,
    rooms_max: float | None = None,
    sort: str = "p_over_cap",
    order: Literal["asc", "desc"] = "desc",
) -> pd.DataFrame:
    """Flats matching the explorer filters, sorted (shared by the JSON and CSV endpoints)."""
    if sort not in SORTABLE:
        raise HTTPException(422, f"cannot sort by {sort!r}")
    data = store.flats()
    for column, chosen in (
        ("portal", portal),
        ("category", category),
        ("prob_class", status),
        ("bezirk", bezirk),
    ):
        if chosen:
            data = data[data[column].isin(chosen)]
    if q:
        text = data[TEXT_SEARCH].fillna("").astype(str).agg(" ".join, axis=1)
        data = data[text.str.contains(q, case=False, regex=False)]
    for column, low, high in (("area_m2", area_min, area_max), ("rooms", rooms_min, rooms_max)):
        if low is not None:
            data = data[data[column] >= low]
        if high is not None:
            data = data[data[column] <= high]
    return data.sort_values(sort, ascending=order == "asc", na_position="last", kind="stable")


Flats = Annotated[pd.DataFrame, Depends(filtered_flats)]
ROW_KEYS = list(
    dict.fromkeys(["portal", "listing_id", "lat", "lon", *(c.key for c in all_columns())])
)


@app.get("/api/listings")
def get_listings(
    data: Flats,
    page: Annotated[int, Query(ge=1)] = 1,
    size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 50,
) -> dict[str, Any]:
    """One page of filtered, sorted flats with every explorer column."""
    chunk = data.iloc[(page - 1) * size : page * size]
    return {
        "total": len(data),
        "page": page,
        "size": size,
        "status_counts": {c: int((data["prob_class"] == c).sum()) for c in PROB_CLASSES},
        "rows": _records(chunk, ROW_KEYS),
    }


@app.get("/api/listings.csv", response_class=PlainTextResponse)
def get_listings_csv(data: Flats) -> PlainTextResponse:
    """All filtered flats as CSV with English column names and labelled values."""
    columns = all_columns()
    table = data[[c.key for c in columns]].copy()
    for key, labels in VALUE_LABELS_EN.items():
        if key in table:
            table[key] = table[key].map(lambda v, m=labels: m.get(v, v))
    table.columns = [
        f"{english(c.label)} ({c.unit})" if c.unit else english(c.label) for c in columns
    ]
    return PlainTextResponse(
        table.to_csv(index=False),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="rentcheck_flats.csv"'},
    )


@app.get("/api/listings/{portal}/{listing_id}")
def get_listing(portal: str, listing_id: str) -> dict[str, Any]:
    """Every column of one listing, its features and the other listings of the same flat."""
    listings = store.listings()
    match = listings[(listings["portal"] == portal) & (listings["listing_id"] == listing_id)]
    if match.empty:
        raise HTTPException(404, "listing not found")
    row = match.iloc[0]
    keys = list(
        dict.fromkeys(
            [
                "portal",
                "listing_id",
                "lat",
                "lon",
                "rent_class",
                *(c.key for c in all_columns()),
                "ovm_low",
                "ovm_high",
                "cap_low",
                "cap_high",
            ]
        )
    )
    _, hilfe = store.engine()
    texts = {
        f.id: (english(g.name), FEATURE_TEXT.get(f.id, f.text), sign)
        for g in hilfe.groups.values()
        for sign, feats in (("minus", g.minus), ("plus", g.plus))
        for f in feats
    }
    features = [
        {
            "id": fid,
            "group": texts[fid][0],
            "text": texts[fid][1],
            "sign": texts[fid][2],
            "present": present,
        }
        for fid, present in features_of(row).items()
        if fid in texts
    ]
    siblings = listings[listings["dup_cluster"] == row["dup_cluster"]]
    return {
        "listing": {k: _clean(row[k]) for k in keys},
        "features": features,
        "duplicates": _records(
            siblings, ["portal", "listing_id", "url", "rent_cold", "first_seen", "last_seen"]
        ),
    }


@app.get("/api/map/{level}")
def get_map(
    level: Literal["bezirk", "bezirksregion"],
    category: ListParam = ["regular"],  # noqa: B006
) -> dict[str, Any]:
    """Boundary GeoJSON with flats, share over the limit and median ratio per area."""
    filename, id_prop, name_prop, column = MAP_LEVELS[level]
    flats = store.flats()
    stats = group_stats(flats[flats["category"].isin(category)], column)
    geo = copy.deepcopy(store.boundaries(filename))
    for feature in geo["features"]:
        props = feature["properties"]
        key = props[id_prop]
        row = stats.loc[key] if key in stats.index else None
        n = 0 if row is None else int(row["n"])
        feature["properties"] = {
            "id": str(key),
            "name": props[name_prop],
            "n": n,
            "share": _clean(row["share"]) if row is not None and n >= MIN_MAP_FLATS else None,
            "ratio": _clean(row["ratio"]) if row is not None and n >= MIN_MAP_FLATS else None,
        }
    return {"min_flats": MIN_MAP_FLATS, "geojson": geo}


@app.get("/api/insights")
def get_insights() -> dict[str, Any]:
    """Share over the limit by category, portal, landlord, size and Bezirk; ratio histogram."""
    flats = store.flats()
    regular = flats[flats["category"] == "regular"]
    sizes = pd.cut(regular["area_m2"], SIZE_BINS, labels=SIZE_LABELS).astype(str)
    histogram = {}
    for cat in ("regular", "furnished", "furnished_temporary"):
        values = flats.loc[flats["category"] == cat, "ratio_p50"].dropna().clip(upper=3.99)
        counts, _ = np.histogram(values, bins=HIST_BINS)
        histogram[cat] = [int(c) for c in counts]
    return {
        "min_group": MIN_GROUP,
        "category": _stats_records(group_stats(flats, "category", MIN_GROUP), CATEGORY_LABEL),
        "portal": _stats_records(group_stats(regular, "portal", MIN_GROUP), PORTAL_LABEL),
        "landlord": _stats_records(
            group_stats(regular, "landlord_type", MIN_GROUP), VALUE_LABELS["landlord_type"]
        ),
        "size": _stats_records(
            group_stats(regular.assign(size=sizes), "size", MIN_GROUP).reindex(SIZE_LABELS).dropna()
        ),
        "bezirk": _stats_records(
            group_stats(regular, "bezirk", MIN_GROUP).sort_values("share", ascending=False)
        ),
        "histogram": {"edges": HIST_BINS.tolist(), "counts": histogram},
    }


def _optional_report(filename: str) -> dict[str, Any] | None:
    path = store.settings.paths.resolve("processed") / filename
    return _report(filename, "process") if path.exists() else None


def _report(filename: str, command: str) -> dict[str, Any]:
    path = store.settings.paths.resolve("processed") / filename
    if not path.exists():
        raise HTTPException(404, f"report missing: run `mietcheck {command}`")
    report: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    translated: dict[str, Any] = english(report)
    return translated


@app.get("/api/model")
def get_model() -> dict[str, Any]:
    """Hedonic model report (``mietcheck model``): spatial CV, SHAP importance, effects."""
    return _report("model.json", "analyse")


@app.get("/api/time-on-market")
def get_time_on_market() -> dict[str, Any]:
    """Kaplan-Meier time on market per class and category (``mietcheck analyse``)."""
    return _report("time_on_market.json", "analyse")


@app.get("/api/mietspiegel-change")
def get_mietspiegel_change() -> dict[str, Any]:
    """Change of the comparative rent from the Mietspiegel 2024 to 2026 (``mietcheck analyse``)."""
    return _report("mietspiegel_change.json", "analyse")


@app.get("/api/history")
def get_history() -> dict[str, Any]:
    """Asking rents 2011-2016 against today (``mietcheck history``)."""
    return _report("rent_history.json", "analyse")


@app.get("/api/features")
def get_features() -> list[dict[str, Any]]:
    """Orientierungshilfe groups and their checkboxes for the rent-check form."""
    _, hilfe = store.engine()
    return [
        {
            "id": gid,
            "name": english(group.name),
            "minus": [
                {"id": f.id, "text": FEATURE_TEXT.get(f.id, f.text)}
                for f in group.minus
                if f.kind != "energy"
            ],
            "plus": [
                {"id": f.id, "text": FEATURE_TEXT.get(f.id, f.text)}
                for f in group.plus
                if f.kind != "energy"
            ],
        }
        for gid, group in hilfe.groups.items()
    ]


class CheckRequest(BaseModel):
    """Rent-check form."""

    street: str = ""
    number: str = ""
    plz: str = ""
    area_m2: float = Field(gt=9, le=500)
    year_built: int = Field(ge=1800, le=2030)
    rent_cold: float = Field(gt=0, le=20_000)
    energy_kwh: float | None = Field(default=None, ge=0, le=1000)
    full_equipment: bool = True
    features: dict[str, bool] = Field(default_factory=dict)
    others_absent: bool = False


@app.post("/api/check")
def post_check(body: CheckRequest) -> dict[str, Any]:
    """Legal maximum and probability over the limit for one flat."""
    table, hilfe = store.engine()
    flat = RentCheckInput(**{**body.model_dump(), "energy_kwh": body.energy_kwh or None})
    result = check_rent(flat, table, hilfe, store.addresses(), store.priors())
    legal = result.legal
    return {
        "geo": {
            "precision": result.geo.precision,
            "wohnlagen": sorted(w.value for w in result.geo.wohnlagen),
            "regions": sorted(r.value for r in result.geo.regions),
            "bezirk": result.geo.bezirk,
            "ortsteil": result.geo.ortsteil,
        },
        "in_scope": legal.in_scope,
        "reasons_out_of_scope": legal.reasons_out_of_scope,
        "exempt_new_build": legal.exempt_new_build,
        "cells": [
            {
                "wohnlage": c.wohnlage.value,
                "row": c.row,
                "period": c.period,
                "lower": c.lower,
                "mean": c.mean,
                "upper": c.upper,
            }
            for c in legal.cells
        ],
        "ovm": legal.ovm.model_dump() if legal.ovm else None,
        "cap": legal.cap.model_dump() if legal.cap else None,
        "verdict": result.verdict,
        "p_over_cap": result.p_over_cap,
        "ovm_p10": result.ovm_p10,
        "ovm_p50": result.ovm_p50,
        "ovm_p90": result.ovm_p90,
        "excess_min": result.excess_min(flat),
        "rent_per_m2": body.rent_cold / body.area_m2,
    }


@app.get("/api/methodology", response_class=PlainTextResponse)
def get_methodology() -> str:
    """Methods and limitations as Markdown."""
    return (PROJECT_ROOT / "docs" / "methodology.md").read_text(encoding="utf-8")
