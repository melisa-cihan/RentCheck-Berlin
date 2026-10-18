"""Assess one normalised listing: scope, Mietspiegel query, legal rent and classification."""

from __future__ import annotations

from pydantic import BaseModel

from mietcheck.domain.legal import Classification, RentClass, classify, legal_rent
from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.models import FlatQuery, LegalRentResult
from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.extraction.base import TextFeatures
from mietcheck.geo.wohnlage_index import GeoMatch
from mietcheck.processing.normalize import NormalizedListing

EARLIEST_YEAR = 1800
LIFT_RELEVANT_FLOOR = 5
FULL_EQUIPMENT_HEATING = {
    "central_heating",
    "district_heating",
    "floor_heating",
    "gas_heating",
    "oil_heating",
    "heat_pump",
    "self_contained_central_heating",
    "combined_heat_and_power_plant",
    "electric_heating",
    "night_storage_heater",
    "wood_pellet_heating",
    "solar_heating",
}
STOVE_HEATING = {"stove_heating"}


class Assessment(BaseModel):
    """Everything derived for one listing."""

    category: str  # regular | furnished | temporary | furnished_temporary | excluded
    furnished: bool = False
    temporary: bool = False
    exclusion_reason: str | None = None
    query: FlatQuery | None = None
    legal: LegalRentResult | None = None
    classification: Classification | None = None


def structured_features(listing: NormalizedListing) -> dict[str, bool | None]:
    """Orientierungshilfe features implied by structured portal fields."""
    features: dict[str, bool | None] = {}

    def setf(feature_id: str, value: bool | None) -> None:
        if value is not None:
            features[feature_id] = value

    if listing.balcony is not None:
        setf("whg_kein_balkon", not listing.balcony)
    setf("kue_einbaukueche", listing.fitted_kitchen)
    if listing.cellar is not None:
        setf("geb_kein_keller", not listing.cellar)
    if listing.lift is not None and (listing.floor or 0) >= LIFT_RELEVANT_FLOOR:
        setf("geb_ohne_aufzug_ab_5og", not listing.lift)
    if listing.step_free:
        setf("geb_schwellenarm", True)
    if listing.guest_wc:
        setf("bad_zweites_wc", True)
    if listing.heating_type == "floor_heating":
        setf("whg_fussbodenheizung", True)
    return features


def _full_equipment(listing: NormalizedListing) -> bool | None:
    if listing.heating_type in STOVE_HEATING:
        return False
    if listing.heating_type in FULL_EQUIPMENT_HEATING:
        return True
    return None


def _year_range(listing: NormalizedListing, text: TextFeatures, max_year: int) -> tuple[int, int]:
    year = listing.year_built or text.year_built
    if year:
        return year, year
    low = text.year_min or EARLIEST_YEAR
    high = text.year_max or max_year + 2  # unknown: may also be a new build after the table
    if low > high:  # contradictory hints ("Altbau" and "Neubau-Erstbezug"): ignore both
        return EARLIEST_YEAR, max_year + 2
    return low, high


def _exclusion(listing: NormalizedListing, text: TextFeatures) -> str | None:
    if listing.rent_cold is None:
        return "no net cold rent"
    if not listing.area_m2:
        return "no living area"
    if text.swap:
        return "flat swap"
    if text.wg_room:
        return "room in shared flat"
    if listing.wbs_required or text.wbs_required:
        return "WBS required (rent likely regulated)"
    return None


def assess(
    listing: NormalizedListing,
    geo: GeoMatch,
    text: TextFeatures,
    table: MietspiegelTable,
    hilfe: Orientierungshilfe,
) -> Assessment:
    """Run the legal-rent engine for one listing; never raises for missing data."""
    reason = _exclusion(listing, text)
    if reason:
        return Assessment(category="excluded", exclusion_reason=reason)
    assert listing.rent_cold is not None and listing.area_m2 is not None
    furnished, temporary = bool(text.furnished), bool(text.temporary)
    category = {
        (False, False): "regular",
        (True, False): "furnished",
        (False, True): "temporary",
        (True, True): "furnished_temporary",
    }[(furnished, temporary)]
    year_min, year_max = _year_range(listing, text, table.max_year)
    features = {**text.mietspiegel, **structured_features(listing)}
    query = FlatQuery(
        area_m2=listing.area_m2,
        year_min=year_min,
        year_max=year_max,
        wohnlagen=geo.wohnlagen,
        regions=geo.regions,
        features=features,
        energy_kwh=listing.energy_kwh,
        energy_is_demand=listing.energy_type == "demand",
        full_equipment=_full_equipment(listing),
    )
    legal = legal_rent(query, table, hilfe)
    classification = classify(listing.rent_cold, listing.area_m2, legal)
    return Assessment(
        category=category,
        furnished=furnished,
        temporary=temporary,
        query=query,
        legal=legal,
        classification=classification,
    )


__all__ = ["Assessment", "RentClass", "assess", "structured_features"]
