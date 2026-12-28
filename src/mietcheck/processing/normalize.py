"""Turn portal-specific payloads into one :class:`NormalizedListing` per listing.

Only structured fields are mapped here. Free-text extraction (furnished, temporary lease,
Mietspiegel features ...) happens in :mod:`mietcheck.extraction`.
"""

from __future__ import annotations

import html
from collections.abc import Callable
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from mietcheck.collector.parsing import parse_german_number
from mietcheck.processing.location import ListingLocation, extract_location

MIN_YEAR, MAX_YEAR = 1700, 2030  # plausible years built

YES_NO = {"y": True, "n": False}
ENERGY_TYPES = {"energy_required": "demand", "energy_consumption": "consumption"}
NO_INFORMATION = {None, "", "no_information"}


class NormalizedListing(BaseModel):
    """Portal-independent listing record. ``None`` always means "unknown"."""

    portal: str
    listing_id: str
    url: str
    first_seen: datetime
    last_seen: datetime
    times_seen: int
    title: str | None = None
    description: str | None = None
    rent_cold: float | None = None
    rent_total: float | None = None
    service_charge: float | None = None
    heating_costs: float | None = None
    area_m2: float | None = None
    rooms: float | None = None
    floor: int | None = None
    year_built: int | None = None
    new_build: bool | None = None
    condition: str | None = None
    interior_quality: str | None = None
    heating_type: str | None = None
    flat_type: str | None = None
    energy_kwh: float | None = None
    energy_type: str | None = None  # consumption | demand
    energy_class: str | None = None
    balcony: bool | None = None
    fitted_kitchen: bool | None = None
    lift: bool | None = None
    cellar: bool | None = None
    garden: bool | None = None
    guest_wc: bool | None = None
    step_free: bool | None = None
    wbs_required: bool | None = None
    landlord_type: str | None = None  # private | commercial | public
    landlord_hash: str | None = None
    landlord_name: str | None = None  # only for public housing companies
    location: ListingLocation = ListingLocation()


def _float(value: Any) -> float | None:
    if value in NO_INFORMATION:
        return None
    if isinstance(value, int | float):
        return float(value)
    return parse_german_number(str(value))


def _int(value: Any) -> int | None:
    number = _float(value)
    return int(number) if number is not None else None


def _year(value: Any) -> int | None:
    """Year built; impossible values (typos such as 1016) count as unknown."""
    year = _int(value)
    return year if year is not None and MIN_YEAR <= year <= MAX_YEAR else None


def _text(value: Any) -> str | None:
    return None if value in NO_INFORMATION else html.unescape(str(value))


# --- ImmoScout -----------------------------------------------------------------------------


def _immoscout_checks(detail: dict[str, Any]) -> set[str]:
    """Labels of CHECK attributes (only listed when ticked)."""
    return {
        attribute.get("label", "").rstrip(":")
        for section in detail.get("sections", [])
        for attribute in section.get("attributes", []) or []
        if attribute.get("type") == "CHECK"
    }


def _immoscout_description(detail: dict[str, Any]) -> str | None:
    blocks = [
        f"{section.get('title')}:\n{section.get('text', '').strip()}"
        for section in detail.get("sections", [])
        if section.get("type") == "TEXT_AREA" and section.get("text")
    ]
    return "\n\n".join(blocks) or None


def _immoscout(summary: dict[str, Any], detail: dict[str, Any] | None) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "title": summary.get("title"),
        "rent_total": summary.get("total_rent"),
        "area_m2": summary.get("area_m2"),
        "rooms": summary.get("rooms"),
        "energy_class": summary.get("energy_class"),
        "landlord_type": "private" if summary.get("is_private") else "commercial",
    }
    if not detail:
        return fields
    a = detail.get("attributes", {})
    checks = _immoscout_checks(detail)
    fields.update(
        {
            "description": _immoscout_description(detail),
            "rent_cold": _float(a.get("obj_baseRent")),
            "rent_total": _float(a.get("obj_totalRent")) or fields["rent_total"],
            "service_charge": _float(a.get("obj_serviceCharge")),
            "heating_costs": _float(a.get("obj_heatingCosts")),
            "area_m2": _float(a.get("obj_livingSpace")) or fields["area_m2"],
            "rooms": _float(a.get("obj_noRooms")) or fields["rooms"],
            "floor": _int(a.get("obj_floor")),
            "year_built": _year(a.get("obj_yearConstructed")),
            "new_build": YES_NO.get(a.get("obj_newlyConst")),
            "condition": _text(a.get("obj_condition")),
            "interior_quality": _text(a.get("obj_interiorQual")),
            "heating_type": _text(a.get("obj_heatingType")),
            "flat_type": _text(a.get("obj_typeOfFlat")),
            "energy_kwh": _float(a.get("obj_thermalChar")),
            "energy_type": ENERGY_TYPES.get(a.get("obj_energyType")),
            "energy_class": _text(a.get("obj_energyEfficiencyClass")) or fields["energy_class"],
            "balcony": YES_NO.get(a.get("obj_balcony")),
            "fitted_kitchen": YES_NO.get(a.get("obj_hasKitchen")),
            "lift": YES_NO.get(a.get("obj_lift")),
            "cellar": YES_NO.get(a.get("obj_cellar")),
            "garden": YES_NO.get(a.get("obj_garden")),
            "step_free": YES_NO.get(a.get("obj_barrierFree")),
            "guest_wc": True if "Gäste-WC" in checks else None,
            "wbs_required": True if "Wohnberechtigungsschein erforderlich" in checks else None,
            "landlord_type": "private"
            if str(a.get("obj_privateOffer")).lower() == "true"
            else "commercial",
            "landlord_hash": detail.get("landlord_hash"),
        }
    )
    return fields


# --- Kleinanzeigen -------------------------------------------------------------------------

KA_TAGS = {
    "Balkon": "balcony",
    "Terrasse": "balcony",
    "Einbauküche": "fitted_kitchen",
    "Aufzug": "lift",
    "Keller": "cellar",
    "Garten/-mitnutzung": "garden",
    "Garten": "garden",
    "Gäste-WC": "guest_wc",
    "Stufenloser Zugang": "step_free",
}


def _kleinanzeigen(summary: dict[str, Any], detail: dict[str, Any] | None) -> dict[str, Any]:
    fields: dict[str, Any] = {
        "title": summary.get("title"),
        "rent_cold": summary.get("price"),
        "area_m2": summary.get("area_m2"),
        "rooms": summary.get("rooms"),
    }
    if not detail:
        return fields
    details = detail.get("details", {})
    fields.update(
        {
            "title": detail.get("title") or fields["title"],
            "description": detail.get("description"),
            "rent_cold": parse_german_number(detail.get("price")) or fields["rent_cold"],
            "rent_total": _float(details.get("Warmmiete")),
            "service_charge": _float(details.get("Nebenkosten")),
            "heating_costs": _float(details.get("Heizkosten")),
            "area_m2": _float(details.get("Wohnfläche")) or fields["area_m2"],
            "rooms": _float(details.get("Zimmer")) or fields["rooms"],
            "floor": _int(details.get("Etage")),
            "year_built": _year(details.get("Baujahr")),
            "flat_type": details.get("Wohnungstyp"),
            "wbs_required": {"Ja": True, "Nein": False}.get(
                details.get("Wohnberechtigungsschein (WBS)", "")
            ),
            "landlord_type": "commercial" if detail.get("commercial") else "private",
        }
    )
    for tag in detail.get("tags", []):
        if tag in KA_TAGS:
            fields[KA_TAGS[tag]] = True
    return fields


# --- inberlinwohnen / Immowelt -------------------------------------------------------------

ENERGY_PASS = {"Verbrauchsausweis": "consumption", "Bedarfsausweis": "demand"}


def _inberlinwohnen(summary: dict[str, Any], _: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "title": summary.get("title"),
        "rent_cold": summary.get("rent_net_eur"),
        "rent_total": _float(summary.get("rentGross")),
        "service_charge": _float(summary.get("extraCosts")),
        "area_m2": summary.get("area_m2"),
        "rooms": _float(summary.get("rooms")),
        "floor": _int(summary.get("level")),
        "year_built": _year(summary.get("constructionYear")),
        "energy_kwh": _float(summary.get("finalEnergyValue")),
        "energy_type": ENERGY_PASS.get(summary.get("energyPassType") or ""),
        "wbs_required": True if summary.get("wbs_hint") else None,
        "landlord_type": "public",
        "landlord_name": summary.get("company"),
    }


def _immowelt(summary: dict[str, Any], _: dict[str, Any] | None) -> dict[str, Any]:
    is_cold = (summary.get("price_label") or "").lower() == "kaltmiete"
    return {
        "rent_cold": summary.get("price") if is_cold else None,
        "rent_total": summary.get("price") if not is_cold else None,
        "area_m2": summary.get("area_m2"),
        "rooms": summary.get("rooms"),
        "floor": summary.get("floor"),
        "energy_class": summary.get("energy_class"),
        "description": summary.get("teaser"),
    }


MAPPERS: dict[str, Callable[[dict[str, Any], dict[str, Any] | None], dict[str, Any]]] = {
    "immoscout": _immoscout,
    "kleinanzeigen": _kleinanzeigen,
    "inberlinwohnen": _inberlinwohnen,
    "immowelt": _immowelt,
}


def normalize(
    portal: str,
    listing_id: str,
    url: str,
    seen: tuple[datetime, datetime, int],
    summary: dict[str, Any],
    detail: dict[str, Any] | None,
) -> NormalizedListing:
    """Map one stored listing (search summary + optional detail) to the common schema."""
    first_seen, last_seen, times_seen = seen
    return NormalizedListing(
        portal=portal,
        listing_id=listing_id,
        url=url,
        first_seen=first_seen,
        last_seen=last_seen,
        times_seen=times_seen,
        location=extract_location(portal, summary, detail),
        **MAPPERS[portal](summary, detail),
    )
