"""Integration test: collector database -> processed table, on a small fixture (no network)."""

from pathlib import Path

import pandas as pd
import pytest

from mietcheck.collector.models import ListingStub
from mietcheck.processing.location import extract_location
from mietcheck.processing.pipeline import iter_listings
from mietcheck.storage.sqlite_repo import ListingRepository
from tests.fixtures import LISTINGS, immoscout_detail, make_db, process_fixture


@pytest.fixture(scope="module")
def processed(tmp_path_factory: pytest.TempPathFactory) -> pd.DataFrame:
    frame, priors = process_fixture(make_db(tmp_path_factory.mktemp("db") / "mietcheck.db"))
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
    location = extract_location("immoscout", {}, immoscout_detail(1000, ""))
    assert location.address.locality is None
    assert location.address.street == "Teststraße"
