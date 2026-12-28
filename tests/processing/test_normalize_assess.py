from datetime import UTC, datetime
from pathlib import Path

import pytest

from mietcheck.domain.models import Region, Wohnlage
from mietcheck.extraction.base import TextFeatures
from mietcheck.extraction.regex_extractor import RegexExtractor
from mietcheck.geo.wohnlage_index import GeoMatch
from mietcheck.processing.assess import assess, structured_features
from mietcheck.processing.normalize import NormalizedListing, _year, normalize
from mietcheck.reference.loader import load_orientierungshilfe, load_table

REFERENCE = Path(__file__).resolve().parents[2] / "data" / "reference"
SEEN = (datetime(2026, 10, 1, tzinfo=UTC), datetime(2026, 10, 2, tzinfo=UTC), 3)

IMMOSCOUT_DETAIL = {
    "sections": [
        {"type": "TEXT_AREA", "title": "Objektbeschreibung", "text": "Altbau mit Stuck"},
        {"type": "ATTRIBUTE_LIST", "attributes": [{"type": "CHECK", "label": "Gäste-WC:"}]},
    ],
    "attributes": {
        "obj_baseRent": "955",
        "obj_serviceCharge": "375",
        "obj_totalRent": "1330",
        "obj_livingSpace": "50",
        "obj_noRooms": "2",
        "obj_floor": "3",
        "obj_yearConstructed": "1910",
        "obj_balcony": "y",
        "obj_cellar": "n",
        "obj_hasKitchen": "y",
        "obj_lift": "n",
        "obj_privateOffer": "true",
        "obj_heatingType": "central_heating",
        "obj_thermalChar": "130",
        "obj_energyType": "energy_consumption",
        "obj_condition": "no_information",
    },
    "landlord_hash": "abc",
}


@pytest.fixture(scope="module")
def engine():  # type: ignore[no-untyped-def]
    return (
        load_table(REFERENCE / "mietspiegel_2026.csv"),
        load_orientierungshilfe(REFERENCE / "spanneneinordnung_2026.yaml"),
    )


def _immoscout() -> NormalizedListing:
    return normalize(
        "immoscout", "1", "u", SEEN, {"title": "2 Zi", "is_private": True}, IMMOSCOUT_DETAIL
    )


def test_immoscout_mapping() -> None:
    listing = _immoscout()
    assert (listing.rent_cold, listing.service_charge, listing.area_m2) == (955, 375, 50)
    assert (listing.year_built, listing.floor, listing.energy_type) == (1910, 3, "consumption")
    assert (listing.balcony, listing.cellar, listing.guest_wc) == (True, False, True)
    assert listing.condition is None  # "no_information"
    assert listing.landlord_type == "private"
    assert "Stuck" in (listing.description or "")


def test_structured_features() -> None:
    features = structured_features(_immoscout())
    assert features["whg_kein_balkon"] is False
    assert features["geb_kein_keller"] is True
    assert features["kue_einbaukueche"] is True
    assert features["bad_zweites_wc"] is True
    assert "geb_ohne_aufzug_ab_5og" not in features  # third floor: lift irrelevant


def test_assess_regular_listing(engine) -> None:  # type: ignore[no-untyped-def]
    table, hilfe = engine
    geo = GeoMatch(
        precision="address",
        wohnlagen=frozenset({Wohnlage.MITTEL}),
        regions=frozenset({Region.WEST}),
    )
    listing = _immoscout()
    text = RegexExtractor().extract(listing.title, listing.description)
    result = assess(listing, geo, text, table, hilfe)
    assert result.category == "regular"
    assert result.legal and result.legal.in_scope and len(result.legal.cells) == 1
    assert result.classification and result.classification.rent_class.value == "definitely_over"


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (TextFeatures(swap=True), "flat swap"),
        (TextFeatures(wg_room=True), "room in shared flat"),
        (TextFeatures(wbs_required=True), "WBS required (rent likely regulated)"),
    ],
)
def test_exclusions(engine, text: TextFeatures, reason: str) -> None:  # type: ignore[no-untyped-def]
    table, hilfe = engine
    result = assess(_immoscout(), GeoMatch(precision="none"), text, table, hilfe)
    assert (result.category, result.exclusion_reason) == ("excluded", reason)


def test_missing_cold_rent_excluded(engine) -> None:  # type: ignore[no-untyped-def]
    table, hilfe = engine
    listing = normalize("immoscout", "2", "u", SEEN, {"total_rent": 1300, "area_m2": 50}, None)
    result = assess(listing, GeoMatch(precision="none"), TextFeatures(), table, hilfe)
    assert result.exclusion_reason == "no net cold rent"


def test_furnished_category_and_contradictory_year_hints(engine) -> None:  # type: ignore[no-untyped-def]
    table, hilfe = engine
    listing = _immoscout().model_copy(update={"year_built": None})
    text = TextFeatures(furnished=True, year_min=2015, year_max=1949)
    result = assess(listing, GeoMatch(precision="none"), text, table, hilfe)
    assert result.category == "furnished" and result.furnished and not result.temporary
    both = assess(
        listing,
        GeoMatch(precision="none"),
        TextFeatures(furnished=True, temporary=True),
        table,
        hilfe,
    )
    assert both.category == "furnished_temporary"
    assert result.query and (result.query.year_min, result.query.year_max) == (1800, 2026)


def test_regex_extractor_flags() -> None:
    features = RegexExtractor().extract(
        "Möblierte Wohnung auf Zeit", "Altbau mit Stuck und Parkett, Wanne und Dusche, EBK"
    )
    assert features.furnished and features.temporary
    assert features.year_max == 1949
    assert {
        "whg_stuck",
        "whg_hochwertiger_boden",
        "kue_einbaukueche",
        "bad_separate_dusche",
    } <= features.mietspiegel.keys()
    assert RegexExtractor().extract("Unmöblierte Wohnung", None).furnished is None
    assert RegexExtractor().extract(None, "Baujahr: 1972").year_built == 1972


def test_impossible_year_built_counts_as_unknown() -> None:
    assert [_year(v) for v in ("1016", "1700", "1910", "2026", "20199", None)] == [
        None,
        1700,
        1910,
        2026,
        None,
        None,
    ]
