"""Presentation-independent views on the processed listings, shared by the Streamlit app and the
web API so that both show identical numbers.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

CAP_FACTOR = 1.10
PROB_CLASSES = ["likely_over", "uncertain", "likely_compliant"]
CATEGORIES = ["regular", "furnished", "temporary", "furnished_temporary"]
STATUS_LABEL = {
    "likely_over": "wahrscheinlich über Grenze",
    "uncertain": "unklar",
    "likely_compliant": "wahrscheinlich zulässig",
}
CATEGORY_LABEL = {
    "regular": "regulär",
    "furnished": "nur möbliert",
    "temporary": "nur befristet",
    "furnished_temporary": "möbliert + befristet",
}
PORTAL_LABEL = {
    "immoscout": "ImmoScout24",
    "kleinanzeigen": "Kleinanzeigen",
    "inberlinwohnen": "inberlinwohnen (landeseigen)",
    "immowelt": "Immowelt",
}
LANDLORD_LABEL = {"private": "privat", "commercial": "gewerblich", "public": "landeseigen"}
RENT_CLASS_LABEL = {
    "definitely_over": "sicher über Grenze",
    "possibly_over": "möglicherweise über Grenze",
    "definitely_compliant": "sicher zulässig",
    "not_assessable": "nicht bewertbar",
}


@dataclass(frozen=True)
class Column:
    """One explorer column: data key, German label, display kind and unit."""

    key: str
    label: str
    kind: str = "text"  # text | number | money | percent | bool | date | link | status
    digits: int = 0
    unit: str = ""


# Columns grouped by topic. The explorer shows the pinned columns plus one group at a time
# (no horizontal scrolling) and every column of a listing in its detail view.
PINNED = [
    Column("url", "Inserat", "link"),
    Column("bezirk", "Bezirk"),
    Column("prob_class", "Einordnung", "status"),
    Column("p_over_cap", "P(über Grenze)", "percent"),
]
COLUMN_GROUPS: dict[str, list[Column]] = {
    "Miete": [
        Column("rent_cold", "Kaltmiete", "money", unit="€"),
        Column("eur_m2", "Kaltmiete/m²", "number", 2, "€"),
        Column("ratio_p50", "Miete / Vergleichsmiete", "number", 2, "×"),
        Column("excess_p50", "Überschreitung (Median)", "money", unit="€"),
        Column("rent_total", "Warmmiete", "money", unit="€"),
        Column("service_charge", "Nebenkosten", "money", unit="€"),
        Column("heating_costs", "Heizkosten", "money", unit="€"),
    ],
    "Mietspiegel": [
        Column("ovm_p10", "Vergleichsmiete P10", "number", 2, "€/m²"),
        Column("ovm_p50", "Vergleichsmiete Median", "number", 2, "€/m²"),
        Column("ovm_p90", "Vergleichsmiete P90", "number", 2, "€/m²"),
        Column("ovm_low", "strikt min.", "number", 2, "€/m²"),
        Column("ovm_high", "strikt max.", "number", 2, "€/m²"),
        Column("rent_class", "strikte Einordnung"),
        Column("severity", "Schwere"),
        Column("n_cells", "Mietspiegelfelder", "number"),
        Column("n_features_known", "bekannte Merkmale", "number"),
    ],
    "Lage": [
        Column("street", "Straße"),
        Column("plz", "PLZ"),
        Column("ortsteil", "Ortsteil"),
        Column("region", "Ost/West"),
        Column("wohnlage", "Wohnlage"),
        Column("geo_precision", "Lagegenauigkeit"),
        Column("plr_id", "LOR-Planungsraum"),
    ],
    "Wohnung": [
        Column("area_m2", "Fläche", "number", 1, "m²"),
        Column("rooms", "Zimmer", "number", 1),
        Column("floor", "Etage", "number"),
        Column("year_built", "Baujahr", "number"),
        Column("condition", "Zustand"),
        Column("heating_type", "Heizung"),
        Column("energy_kwh", "Energiekennwert", "number", 0, "kWh/m²a"),
        Column("energy_class", "Energieklasse"),
        Column("balcony", "Balkon", "bool"),
        Column("fitted_kitchen", "Einbauküche", "bool"),
        Column("lift", "Aufzug", "bool"),
        Column("cellar", "Keller", "bool"),
        Column("garden", "Garten", "bool"),
        Column("step_free", "stufenlos", "bool"),
    ],
    "Inserat": [
        Column("portal", "Portal"),
        Column("title", "Titel"),
        Column("category", "Kategorie"),
        Column("landlord_type", "Vermieter"),
        Column("first_seen", "zuerst gesehen", "date"),
        Column("last_seen", "zuletzt gesehen", "date"),
        Column("dup_size", "Inserate dieser Wohnung", "number"),
        Column("dup_portals", "Portale"),
        Column("comprehensive_modernisation", "umfassend modernisiert", "bool"),
        Column("exempt_new_build", "Neubau-Ausnahme", "bool"),
        Column("extractor", "Merkmalsextraktion"),
    ],
}
VALUE_LABELS: dict[str, dict[str, str]] = {
    "prob_class": STATUS_LABEL,
    "category": CATEGORY_LABEL,
    "portal": PORTAL_LABEL,
    "landlord_type": LANDLORD_LABEL,
    "rent_class": RENT_CLASS_LABEL,
}


def all_columns() -> list[Column]:
    """Pinned columns followed by every group column (no duplicates)."""
    seen: set[str] = set()
    out = []
    for column in [*PINNED, *(c for group in COLUMN_GROUPS.values() for c in group)]:
        if column.key not in seen:
            seen.add(column.key)
            out.append(column)
    return out


def load_listings(path: Path) -> pd.DataFrame:
    """Processed listings with the derived per-m² and ratio columns."""
    frame = pd.read_parquet(path)
    frame["eur_m2"] = frame["rent_cold"] / frame["area_m2"]
    frame["ratio_p50"] = frame["eur_m2"] / frame["ovm_p50"]
    frame["excess_p50"] = (
        frame["rent_cold"] - CAP_FACTOR * frame["ovm_p50"] * frame["area_m2"]
    ).clip(lower=0)
    frame["bzr_id"] = frame["plr_id"].str[:6]
    return frame


def assessed(frame: pd.DataFrame) -> pd.DataFrame:
    """Unique flats (canonical records) with a probabilistic estimate."""
    return frame[frame["is_canonical"] & frame["prob_class"].notna()]


def group_stats(frame: pd.DataFrame, by: str, min_n: int = 1) -> pd.DataFrame:
    """Flats, share likely over the cap and median rent ratio per group (``n >= min_n``)."""
    grouped = frame.groupby(by).agg(
        n=("listing_id", "size"),
        share=("prob_class", lambda s: (s == "likely_over").mean()),
        ratio=("ratio_p50", "median"),
    )
    return grouped[grouped["n"] >= min_n]


def class_shares(frame: pd.DataFrame) -> pd.DataFrame:
    """Count and share of each probabilistic class per category (rows: categories)."""
    counts = (
        frame.groupby(["category", "prob_class"])
        .size()
        .unstack(fill_value=0)
        .reindex(index=CATEGORIES, columns=PROB_CLASSES, fill_value=0)
    )
    totals = counts.sum(axis=1).replace(0, 1)
    shares = counts.div(totals, axis=0)
    return pd.concat({"n": counts, "share": shares}, axis=1)


def summary(frame: pd.DataFrame) -> dict[str, Any]:
    """Headline numbers for the overview page."""
    flats = assessed(frame)
    regular = flats[flats["category"] == "regular"]
    over = regular[regular["prob_class"] == "likely_over"]
    return {
        "listings": len(frame),
        "flats": int(frame["dup_cluster"].nunique()),
        "assessed_regular": len(regular),
        "share_over": float((regular["prob_class"] == "likely_over").mean()),
        "median_excess": float(over["excess_p50"].median()) if len(over) else None,
        "median_ratio": float(regular["ratio_p50"].median()) if len(regular) else None,
        "days": int((frame["last_seen"].max() - frame["first_seen"].min()).days + 1),
        "last_update": frame["last_seen"].max().isoformat(),
    }


def new_per_day(frame: pd.DataFrame) -> pd.Series:
    """Number of newly seen flats (duplicate clusters) per day."""
    first = frame.groupby("dup_cluster")["first_seen"].min()
    counts: pd.Series = first.dt.date.value_counts().sort_index()
    return counts


def features_of(row: pd.Series) -> dict[str, bool]:
    """Orientierungshilfe features known for a listing (from its stored query)."""
    raw = row.get("query_json")
    if not isinstance(raw, str) or not raw:
        return {}
    known = json.loads(raw).get("features", {})
    return {k: bool(v) for k, v in known.items() if v is not None}
