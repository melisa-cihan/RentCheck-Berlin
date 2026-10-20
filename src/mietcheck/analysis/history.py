"""Asking rents then and now: Wayback captures of ImmoScout (2011–2016) against today's listings.

Both sides are ImmoScout search results, so the comparison is like for like. Each listing counts
once per year (its first observation); implausible rents (typos, parking spaces, rooms) are
dropped by the same per-m² bounds on both sides.
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd

EUR_M2_RANGE = (3.0, 45.0)
AREA_RANGE = (15.0, 300.0)
MIN_YEAR_LISTINGS = 1000  # years with fewer unique listings are too thin (2017, 2019 captures)
MIN_GROUP = 30
CURRENT = "2026"
HISTORIC_FIELDS = ["listing_id", "year", "capture_ts", "rent_cold", "area_m2", "rooms"]
_ORTSTEIL = re.compile(r"([^,()]+?)\s*\(([^)]+)\)\s*,\s*Berlin\s*$")
ORTSTEIL_ALIASES = {"Treptow": "Alt-Treptow"}  # ImmoScout's name -> official Ortsteil


def ortsteil_from_address(address: object) -> str | None:
    """'Weichselstr. 9, Friedrichshain (Friedrichshain), Berlin' -> 'Friedrichshain'."""
    if not isinstance(address, str):
        return None
    match = _ORTSTEIL.search(address)
    if not match:
        return None
    name = match.group(1).strip()
    name = name.removeprefix("Berlin").strip() or name  # 2011 layout: "BerlinMitte (Mitte)"
    return ORTSTEIL_ALIASES.get(name, name)


def load_historic(db_path: Path) -> pd.DataFrame:
    """One row per listing and year: rent, area and Ortsteil at the first observation."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = [
            {"listing_id": listing_id, "year": ts[:4], "capture_ts": ts, **json.loads(fields)}
            for listing_id, ts, fields in conn.execute(
                "SELECT listing_id, capture_ts, fields_json FROM observations"
            )
        ]
    finally:
        conn.close()
    frame = pd.DataFrame(rows).reindex(columns=[*HISTORIC_FIELDS, "address"])
    frame = frame.sort_values("capture_ts")
    frame = frame.drop_duplicates(["listing_id", "year"], keep="first")
    frame["ortsteil"] = frame["address"].map(ortsteil_from_address)
    return frame[[*HISTORIC_FIELDS, "ortsteil"]].drop(columns="capture_ts")


def _plausible(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.dropna(subset=["rent_cold", "area_m2"]).copy()
    out["eur_m2"] = out["rent_cold"] / out["area_m2"]
    return out[out["eur_m2"].between(*EUR_M2_RANGE) & out["area_m2"].between(*AREA_RANGE)]


def combine(
    historic: pd.DataFrame, current: pd.DataFrame, bezirk_of: dict[str, str]
) -> pd.DataFrame:
    """Historic and current ImmoScout listings in one table (year, bezirk, eur_m2)."""
    then = historic.assign(bezirk=historic["ortsteil"].map(bezirk_of))
    now = current[(current["portal"] == "immoscout") & (current["category"] != "excluded")]
    now = now.assign(year=CURRENT)[["listing_id", "year", "rent_cold", "area_m2", "bezirk"]]
    both = _plausible(pd.concat([then, now], ignore_index=True))
    counts = both["year"].value_counts()
    return both[both["year"].isin(counts[counts >= MIN_YEAR_LISTINGS].index)]


def yearly(both: pd.DataFrame) -> pd.DataFrame:
    """Median, quartiles and count of the asking rent per m² per year."""
    return (
        both.groupby("year")["eur_m2"]
        .agg(
            n="size",
            p25=lambda s: s.quantile(0.25),
            median="median",
            p75=lambda s: s.quantile(0.75),
        )
        .reset_index()
    )


def by_bezirk(both: pd.DataFrame, base_year: str) -> pd.DataFrame:
    """Median per m² per Bezirk in ``base_year`` and now, with the change in percent."""
    medians = (
        both.dropna(subset=["bezirk"])
        .groupby(["bezirk", "year"])["eur_m2"]
        .agg(["median", "size"])
        .unstack("year")
    )
    out = pd.DataFrame(
        {
            "then": medians["median"][base_year],
            "now": medians["median"][CURRENT],
            "n_then": medians["size"][base_year],
            "n_now": medians["size"][CURRENT],
        }
    ).dropna()
    out = out[(out["n_then"] >= MIN_GROUP) & (out["n_now"] >= MIN_GROUP)]
    out["change"] = out["now"] / out["then"] - 1
    return out.sort_values("change", ascending=False).reset_index()


def history_report(both: pd.DataFrame) -> dict[str, Any]:
    """JSON-ready report: yearly medians and Bezirk change from the best-covered early year."""
    years = yearly(both)
    early = years[years["year"] != CURRENT]
    base = str(early.sort_values("n")["year"].iloc[-1]) if len(early) else CURRENT
    return {
        "source": "ImmoScout24-Suchergebnisse (Wayback Machine) und eigene Erhebung",
        "base_year": base,
        "current_year": CURRENT,
        "yearly": years.to_dict("records"),
        "bezirke": by_bezirk(both, base).to_dict("records"),
    }
