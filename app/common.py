"""Shared data loading, colours and layout helpers for the Streamlit app (presentation only)."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import streamlit as st

from mietcheck.analysis.views import (  # noqa: F401  (re-exported for the pages)
    CATEGORY_LABEL,
    PORTAL_LABEL,
    STATUS_LABEL,
    assessed,
    load_listings,
)
from mietcheck.geo.wohnlage_index import WohnlageIndex
from mietcheck.reference.loader import load_orientierungshilfe, load_table, table_path
from mietcheck.settings import get_settings

ROOT = Path(__file__).resolve().parents[1]
EDITION = 2026

# Colours (validated reference palette, see dataviz guidelines): status colours for the three
# compliance classes (always shown with a label), one blue ramp for magnitudes, categorical
# slots 1-3 for up to three series.
STATUS = {"likely_over": "#d03b3b", "uncertain": "#fab219", "likely_compliant": "#0ca30c"}
CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a"]
BLUE_RAMP = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]


def page(title: str, icon: str = "🏠") -> None:
    """Common page setup with the demo-data banner when not on real data."""
    st.set_page_config(page_title=f"RentCheck Berlin – {title}", page_icon=icon, layout="wide")
    if get_settings().data_source != "real":
        st.warning("DEMO DATA – synthetische Testdaten, keine Ergebnisse.", icon="⚠️")


@st.cache_data(show_spinner="Lade Inserate …")
def listings() -> pd.DataFrame:
    """Processed listings (one row per listing, incl. duplicate and estimate columns)."""
    return load_listings(get_settings().paths.resolve("processed") / "listings.parquet")


@st.cache_resource(show_spinner="Lade Mietspiegel …")
def engine():  # type: ignore[no-untyped-def]
    """(table, Orientierungshilfe) of the current edition."""
    reference = get_settings().paths.resolve("reference")
    return (
        load_table(table_path(reference, EDITION)),
        load_orientierungshilfe(reference / f"spanneneinordnung_{EDITION}.yaml"),
    )


@st.cache_resource(show_spinner="Lade Adressverzeichnis …")
def address_index() -> WohnlageIndex:
    """Official Wohnlage address register."""
    path = get_settings().paths.resolve("interim") / "geo" / f"addresses_{EDITION}.parquet"
    return WohnlageIndex(pd.read_parquet(path))


@st.cache_data
def priors() -> dict[str, float]:
    """Feature priors estimated by the nightly job (empty: 1 % default for every feature)."""
    path = get_settings().paths.resolve("processed") / "feature_priors.json"
    return json.loads(path.read_text()) if path.exists() else {}


# Map levels: label -> (GeoJSON file, id property, name property, listing column)
MAP_LEVELS = {
    "Bezirk (12)": ("bezirke.geojson", "namgem", "namgem", "bezirk"),
    "Bezirksregion (143, LOR)": ("lor_bezirksregionen.geojson", "bzr_id", "bzr_name", "bzr_id"),
}


@st.cache_data
def boundaries(filename: str) -> dict:  # type: ignore[type-arg]
    """Boundary layer as GeoJSON dict (WGS84)."""
    path = get_settings().paths.resolve("raw") / "geo" / filename
    return json.loads(gpd.read_file(path).to_crs(4326).to_json())


def fmt_eur(value: float, digits: int = 0) -> str:
    """German number format: 1.234,5 €."""
    text = f"{value:,.{digits}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{text} €"
