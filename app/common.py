"""Shared data loading, colours and layout helpers for the Streamlit app (presentation only)."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import streamlit as st

from mietcheck.geo.wohnlage_index import WohnlageIndex
from mietcheck.reference.loader import load_orientierungshilfe, load_table, table_path
from mietcheck.settings import get_settings

ROOT = Path(__file__).resolve().parents[1]
EDITION = 2026

# Colours (validated reference palette, see dataviz guidelines): status colours for the three
# compliance classes (always shown with a label), one blue ramp for magnitudes, categorical
# slots 1-3 for up to three series.
STATUS = {"likely_over": "#d03b3b", "uncertain": "#fab219", "likely_compliant": "#0ca30c"}
STATUS_LABEL = {
    "likely_over": "wahrscheinlich über Grenze",
    "uncertain": "unklar",
    "likely_compliant": "wahrscheinlich zulässig",
}
CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a"]
BLUE_RAMP = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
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


def page(title: str, icon: str = "🏠") -> None:
    """Common page setup with the demo-data banner when not on real data."""
    st.set_page_config(page_title=f"MietCheck Berlin – {title}", page_icon=icon, layout="wide")
    if get_settings().data_source != "real":
        st.warning("DEMO DATA – synthetische Testdaten, keine Ergebnisse.", icon="⚠️")


@st.cache_data(show_spinner="Lade Inserate …")
def listings() -> pd.DataFrame:
    """Processed listings (one row per listing, incl. duplicate and estimate columns)."""
    frame = pd.read_parquet(get_settings().paths.resolve("processed") / "listings.parquet")
    frame["eur_m2"] = frame["rent_cold"] / frame["area_m2"]
    frame["ratio_p50"] = frame["eur_m2"] / frame["ovm_p50"]
    frame["excess_p50"] = (frame["rent_cold"] - 1.1 * frame["ovm_p50"] * frame["area_m2"]).clip(
        lower=0
    )
    frame["bzr_id"] = frame["plr_id"].str[:6]
    return frame


def assessed(frame: pd.DataFrame) -> pd.DataFrame:
    """Unique flats (canonical records) with a probabilistic estimate."""
    return frame[frame["is_canonical"] & frame["prob_class"].notna()]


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
