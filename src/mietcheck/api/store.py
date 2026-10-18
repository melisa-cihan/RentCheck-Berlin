"""Data the web API serves, loaded lazily once and reloaded when the processed file changes."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from threading import Lock
from typing import Any

import pandas as pd

from mietcheck.analysis.views import assessed, load_listings
from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.geo.wohnlage_index import WohnlageIndex
from mietcheck.reference.loader import load_orientierungshilfe, load_table, table_path
from mietcheck.settings import Settings

EDITION = 2026
BOUNDARY_TOLERANCE_DEG = 0.0002  # ~15 m: keeps the GeoJSON small for the browser


class DataStore:
    """Listings, reference data and boundaries for the API (thread-safe lazy loading)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._lock = Lock()
        self._listings: pd.DataFrame | None = None
        self._mtime: float | None = None

    @property
    def listings_path(self) -> Path:
        return self.settings.paths.resolve("processed") / "listings.parquet"

    def listings(self) -> pd.DataFrame:
        """All processed listings; reloaded when the parquet file was rewritten."""
        mtime = self.listings_path.stat().st_mtime
        with self._lock:
            if self._listings is None or mtime != self._mtime:
                self._listings = load_listings(self.listings_path)
                self._mtime = mtime
            return self._listings

    def flats(self) -> pd.DataFrame:
        """Unique flats with a probabilistic estimate."""
        return assessed(self.listings())

    @cache  # noqa: B019  (one store per process)
    def engine(self) -> tuple[MietspiegelTable, Orientierungshilfe]:
        reference = self.settings.paths.resolve("reference")
        return (
            load_table(table_path(reference, EDITION)),
            load_orientierungshilfe(reference / f"spanneneinordnung_{EDITION}.yaml"),
        )

    @cache  # noqa: B019
    def addresses(self) -> WohnlageIndex:
        path = self.settings.paths.resolve("interim") / "geo" / f"addresses_{EDITION}.parquet"
        return WohnlageIndex(pd.read_parquet(path))

    @cache  # noqa: B019
    def priors(self) -> dict[str, float]:
        path = self.settings.paths.resolve("processed") / "feature_priors.json"
        return json.loads(path.read_text()) if path.exists() else {}

    @cache  # noqa: B019
    def boundaries(self, filename: str) -> dict[str, Any]:
        """Simplified WGS84 GeoJSON of a boundary layer."""
        import geopandas as gpd

        frame = gpd.read_file(self.settings.paths.resolve("raw") / "geo" / filename).to_crs(4326)
        frame["geometry"] = frame.geometry.simplify(BOUNDARY_TOLERANCE_DEG)
        geojson: dict[str, Any] = json.loads(frame.to_json())
        return geojson
