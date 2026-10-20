"""Integration test: collector database -> processed table, on a small fixture (no network)."""

from pathlib import Path

import pandas as pd
import pytest

from mietcheck.collector.models import ListingDetail, ListingStub
from mietcheck.extraction.regex_extractor import RegexExtractor
from mietcheck.geo.wohnlage_index import WohnlageIndex
from mietcheck.processing.location import extract_location
from mietcheck.processing.pipeline import iter_listings, process_with_estimates
from mietcheck.reference.loader import load_orientierungshilfe, load_table
from mietcheck.storage.sqlite_repo import ListingRepository

REFERENCE = Path(__file__).resolve().parents[2] / "data" / "reference"
ADDRESSES = pd.DataFrame(
    [("Teststraße", "010", "10115", "mittel", "Ost", 52.53, 13.39, "Mitte")],
    columns=["strasse", "hnr", "plz", "wol", "stadtteil", "lat", "lon", "ortsteil"],
).assign(bezname="Mitte", plr_name="PLR", plr_id="01100101")


def _detail(rent: float, text: str, year: str = "1910") -> dict:  # type: ignore[type-arg]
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
    "1": _detail(1500, "Schöne Altbauwohnung mit Einbauküche."),
    "2": _detail(500, "Günstige Wohnung."),
    "3": _detail(1500, "Möblierte Wohnung, befristet für 6 Monate."),
    "4": _detail(1200, "Wohnungstausch gesucht! Biete 2 Zimmer gegen 3 Zimmer."),
}


@pytest.fixture(scope="module")
def processed(tmp_path_factory: pytest.TempPathFactory) -> pd.DataFrame:
    db = tmp_path_factory.mktemp("db") / "mietcheck.db"
    repo = ListingRepository(db)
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
    frame, priors = process_with_estimates(
        db,
        WohnlageIndex(ADDRESSES),
        load_table(REFERENCE / "mietspiegel_2026.csv"),
        load_orientierungshilfe(REFERENCE / "spanneneinordnung_2026.yaml"),
        RegexExtractor(),
    )
    assert priors and all(0.01 <= p <= 0.95 for p in priors.values())
    return frame.set_index("listing_id")


def test_every_listing_is_processed(processed: pd.DataFrame) -> None:
    assert len(processed) == len(LISTINGS)
    assert (processed["geo_precision"] == "address").all()
    assert (processed["wohnlage"] == "mittel").all() and (processed["region"] == "Ost").all()


def test_categories_and_exclusions(processed: pd.DataFrame) -> None:
    assert processed.loc["1", "category"] == "regular"
    assert processed.loc["3", "category"] == "furnished_temporary"
    assert processed.loc["4", "category"] == "excluded"
    assert processed.loc["4", "exclusion_reason"] == "flat swap"


def test_expensive_flat_is_over_and_cheap_one_compliant(processed: pd.DataFrame) -> None:
    assert processed.loc["1", "prob_class"] == "likely_over"
    assert processed.loc["1", "rent_class"] == "definitely_over"
    assert processed.loc["2", "prob_class"] == "likely_compliant"
    assert (
        processed.loc["1", "ovm_p10"]
        <= processed.loc["1", "ovm_p50"]
        <= processed.loc["1", "ovm_p90"]
    )
    assert pd.isna(processed.loc["4", "prob_class"])


def test_same_portal_listings_online_together_stay_separate(processed: pd.DataFrame) -> None:
    assert processed["dup_cluster"].nunique() == len(LISTINGS)
    assert processed["is_canonical"].all()


def test_iter_listings_reads_details(tmp_path: Path) -> None:
    repo = ListingRepository(tmp_path / "x.db")
    repo.upsert_seen([ListingStub(portal="immoscout", listing_id="9", url="u")], has_details=True)
    repo.close()
    (listing,) = iter_listings(tmp_path / "x.db")
    assert listing.listing_id == "9" and listing.description is None


def test_immoscout_placeholder_is_not_a_place() -> None:
    location = extract_location("immoscout", {}, _detail(1000, ""))
    assert location.address.locality is None
    assert location.address.street == "Teststraße"
