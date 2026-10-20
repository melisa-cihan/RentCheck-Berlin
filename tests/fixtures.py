"""Small, realistic fixture data built with the real pipeline (shared by several test modules)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from shapely.geometry import box

from mietcheck.collector.models import ListingDetail, ListingStub
from mietcheck.extraction.regex_extractor import RegexExtractor
from mietcheck.geo.wohnlage_index import WohnlageIndex
from mietcheck.processing.pipeline import process_with_estimates
from mietcheck.reference.loader import load_orientierungshilfe, load_table
from mietcheck.storage.sqlite_repo import ListingRepository

REFERENCE = Path(__file__).resolve().parents[1] / "data" / "reference"
ADDRESSES = pd.DataFrame(
    [("Teststraße", "010", "10115", "mittel", "Ost", 52.53, 13.39, "Mitte")],
    columns=["strasse", "hnr", "plz", "wol", "stadtteil", "lat", "lon", "ortsteil"],
).assign(bezname="Mitte", plr_name="PLR", plr_id="01100101")


def immoscout_detail(rent: float, text: str, year: str = "1910") -> dict[str, Any]:
    """ImmoScout detail payload for a 60 m² flat at Teststraße 10."""
    return {
        "sections": [{"type": "TEXT_AREA", "title": "Objektbeschreibung", "text": text}],
        "attributes": {
            "obj_baseRent": str(rent),
            "obj_livingSpace": "60",
            "obj_noRooms": "2",
            "obj_yearConstructed": year,
            "obj_street": "Teststra&szlig;e",
            "obj_houseNumber": "10",
            "obj_zipCode": "10115",
            "obj_regio4": "no_information",
        },
    }


LISTINGS = {
    "1": immoscout_detail(1500, "Schöne Altbauwohnung mit Einbauküche."),
    "2": immoscout_detail(500, "Günstige Wohnung."),
    "3": immoscout_detail(1500, "Möblierte Wohnung, befristet für 6 Monate."),
    "4": immoscout_detail(1200, "Wohnungstausch gesucht! Biete 2 Zimmer gegen 3 Zimmer."),
}


def make_db(path: Path) -> Path:
    """Collector database with the fixture listings and their detail pages."""
    repo = ListingRepository(path)
    repo.upsert_seen(
        [
            ListingStub(portal="immoscout", listing_id=i, url=f"u{i}", summary={"title": "2 Zi"})
            for i in LISTINGS
        ],
        has_details=True,
    )
    for listing_id, content in LISTINGS.items():
        repo.save_detail(ListingDetail(portal="immoscout", listing_id=listing_id, content=content))
    repo.close()
    return path


def process_fixture(db: Path) -> tuple[pd.DataFrame, dict[str, float]]:
    """Run the full processing pipeline on ``db``."""
    return process_with_estimates(
        db,
        WohnlageIndex(ADDRESSES),
        load_table(REFERENCE / "mietspiegel_2026.csv"),
        load_orientierungshilfe(REFERENCE / "spanneneinordnung_2026.yaml"),
        RegexExtractor(),
    )


def make_data_dir(root: Path) -> dict[str, Path]:
    """Data directories (raw/interim/processed) as the app and the API expect them."""
    dirs = {name: root / name for name in ("raw", "interim", "processed")}
    for path in dirs.values():
        path.mkdir(parents=True, exist_ok=True)
    frame, priors = process_fixture(make_db(root / "mietcheck.db"))
    frame.to_parquet(dirs["processed"] / "listings.parquet", index=False)
    (dirs["processed"] / "feature_priors.json").write_text(json.dumps(priors))
    (dirs["interim"] / "geo").mkdir()
    ADDRESSES.to_parquet(dirs["interim"] / "geo" / "addresses_2026.parquet")
    geo = dirs["raw"] / "geo"
    geo.mkdir()
    mitte, pankow = box(13.3, 52.5, 13.45, 52.55), box(13.3, 52.55, 13.45, 52.62)
    gpd.GeoDataFrame({"namgem": ["Mitte", "Pankow"]}, geometry=[mitte, pankow], crs=4326).to_file(
        geo / "bezirke.geojson", driver="GeoJSON"
    )
    gpd.GeoDataFrame(
        {"bzr_id": ["011001", "030101"], "bzr_name": ["Tiergarten Süd", "Buch"]},
        geometry=[mitte, pankow],
        crs=4326,
    ).to_file(geo / "lor_bezirksregionen.geojson", driver="GeoJSON")
    return dirs
