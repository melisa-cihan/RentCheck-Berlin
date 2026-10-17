"""inberlinwohnen.de: listings of Berlin's state-owned housing companies (control group).

The page is a Laravel Livewire app; every flat is embedded as JSON in a ``wire:snapshot``
attribute, so the search page already contains all fields we need.
"""

from __future__ import annotations

import json
from typing import Any

from selectolax.lexbor import LexborHTMLParser

from mietcheck.collector.base import PortalAdapter
from mietcheck.collector.models import ListingStub, SearchPage
from mietcheck.collector.parsing import parse_german_number

SEARCH_URL = "https://www.inberlinwohnen.de/wohnungsfinder/"
KEPT_FIELDS = (
    "title",
    "objectId",
    "rooms",
    "area",
    "occupationDate",
    "level",
    "levelsTotal",
    "bathrooms",
    "constructionYear",
    "finalEnergyValue",
    "energyPassType",
    "rentNet",
    "extraCosts",
    "rentGross",
    "createdAt",
)


class InBerlinWohnenAdapter(PortalAdapter):
    """Flats of the municipal housing companies (no detail step needed)."""

    name = "inberlinwohnen"
    has_details = False

    def search_page(self, page: int) -> SearchPage:
        """Return one result page (10 flats)."""
        html = self._client.get(SEARCH_URL, params={"page": page}).text
        stubs: list[ListingStub] = []
        total_results: int | None = None
        per_page: int | None = None
        for node in LexborHTMLParser(html).css("[wire\\:snapshot]"):
            data = json.loads(node.attributes.get("wire:snapshot") or "{}").get("data")
            if not isinstance(data, dict):
                continue
            item = _unwrap(data.get("item"))
            if isinstance(item, dict) and "deeplink" in item:
                stubs.append(self._to_stub(item))
            if "itemIds" in data and data.get("itemsPerPage"):
                total_results = len(_unwrap(data["itemIds"]) or [])
                per_page = int(data["itemsPerPage"])
        total_pages = -(-total_results // per_page) if total_results and per_page else None
        return SearchPage(stubs=stubs, total_pages=total_pages, total_results=total_results)

    def _to_stub(self, item: dict[str, Any]) -> ListingStub:
        address = _unwrap(item.get("address")) or {}
        company = _unwrap(item.get("company")) or {}
        summary = {key: item.get(key) for key in KEPT_FIELDS}
        summary.update(
            {
                "company": (company.get("intern") or company.get("name") or "").strip(),
                "street": address.get("street"),
                "house_number": address.get("number"),
                "plz": address.get("zipCode"),
                "district": address.get("district"),
                "lat": _to_float(address.get("lat")),
                "lon": _to_float(address.get("lon")),
                "rent_net_eur": parse_german_number(item.get("rentNet")),
                "area_m2": parse_german_number(item.get("area")),
                "wbs_hint": "einkommensgrenze" in (item.get("title") or "").lower()
                or "wbs" in (item.get("title") or "").lower(),
            }
        )
        return ListingStub(
            portal=self.name,
            listing_id=str(item["id"]),
            url=item["deeplink"],
            summary=summary,
        )


def _unwrap(value: Any) -> Any:
    """Livewire encodes arrays as ``[payload, {"s": "arr"}]``; return the payload."""
    while isinstance(value, list) and value and not isinstance(value[0], (int, str)):
        value = value[0]
    return value


def _to_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
