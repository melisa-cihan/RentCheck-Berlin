"""Extract location fields from portal-specific listing payloads."""

from __future__ import annotations

import html
from typing import Any

from pydantic import BaseModel

from mietcheck.geo.addresses import ParsedAddress, parse_address

HIDDEN_NUMBERS = {"", "xx", "x", "-"}
PLACEHOLDER = "no_information"  # ImmoScout's value for a field the landlord left empty


class ListingLocation(BaseModel):
    """Everything a portal tells us about where a flat is."""

    raw_text: str | None = None
    address: ParsedAddress = ParsedAddress()
    lat: float | None = None
    lon: float | None = None


def _unescape(value: Any) -> str | None:
    """ImmoScout detail attributes are HTML-escaped ("Dudenstra&szlig;e")."""
    return html.unescape(str(value)) if value and value != PLACEHOLDER else None


def _clean_number(value: Any) -> str | None:
    text = str(value or "").strip()
    return None if text.lower() in HIDDEN_NUMBERS else text


def extract_location(
    portal: str, summary: dict[str, Any], detail: dict[str, Any] | None
) -> ListingLocation:
    """Combine search-level and detail-level location fields of one listing."""
    detail = detail or {}
    if portal == "immoscout":
        attrs = detail.get("attributes", {})
        raw = summary.get("address")
        parsed = parse_address(raw)
        if attrs:
            parsed = ParsedAddress(
                street=_unescape(attrs.get("obj_street")) or parsed.street,
                number=_clean_number(attrs.get("obj_houseNumber")) or parsed.number,
                plz=attrs.get("obj_zipCode") or parsed.plz,
                locality=(_unescape(attrs.get("obj_regio4")) or "").replace("_", " ")
                or parsed.locality,
            )
        return ListingLocation(
            raw_text=raw, address=parsed, lat=summary.get("lat"), lon=summary.get("lon")
        )
    if portal == "kleinanzeigen":
        street = detail.get("street") or ""
        locality = detail.get("locality") or summary.get("plz") or ""
        raw = ", ".join(p for p in (street, locality) if p) or None
        return ListingLocation(raw_text=raw, address=parse_address(raw))
    if portal == "inberlinwohnen":
        number = _clean_number(summary.get("house_number"))
        address = ParsedAddress(
            street=summary.get("street"),
            number=number,
            plz=summary.get("plz"),
            locality=summary.get("district"),
        )
        return ListingLocation(
            raw_text=f"{summary.get('street')} {number or ''}, {summary.get('plz')}",
            address=address,
            lat=summary.get("lat"),
            lon=summary.get("lon"),
        )
    raw = summary.get("address")
    return ListingLocation(raw_text=raw, address=parse_address(raw))
