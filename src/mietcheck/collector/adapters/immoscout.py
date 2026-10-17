"""ImmoScout24 via its mobile-app API.

Endpoints and required User-Agents follow Fredy's reverse-engineered implementation
(https://github.com/orangecoding/fredy, ``lib/services/immoscout/mobileApi.js``, credited in
the README). The API is undocumented and may change without notice.
"""

from __future__ import annotations

from typing import Any

from mietcheck.collector.base import PortalAdapter
from mietcheck.collector.errors import ParseError
from mietcheck.collector.models import ListingDetail, ListingStub, SearchPage
from mietcheck.collector.parsing import parse_german_number, pseudonymise

API = "https://api.mobile.immobilienscout24.de"
SEARCH_USER_AGENT = "ImmoScout_28.1_26.5.2_._"
EXPOSE_USER_AGENT = "ImmoScout_27.3_26.0_._"
EXPOSE_URL = "https://www.immobilienscout24.de/expose/{id}"
SEARCH_PARAMS = {
    "searchType": "region",
    "realestatetype": "apartmentrent",
    "pricetype": "calculatedtotalrent",
    "geocodes": "/de/berlin/berlin",
    "sorting": "-firstactivation",
}
# Detail sections that carry contact data, ads or upsell content only.
DROPPED_SECTION_TYPES = frozenset(
    {
        "AD",
        "AGENTS_CONTACT",
        "AGENTS_INFO",
        "AVAILABLE_SERVICES",
        "CONTACT",
        "COST_CHECK",
        "FRAUD_REPORT",
        "MEDIA",
        "PREMIUM_ADDITIONAL_INFO",
        "REFERENCE_LIST",
        "RELOCATION",
    }
)
LANDLORD_ID_KEYS = ("obj_cId", "obj_cwId")


class ImmoScoutAdapter(PortalAdapter):
    """Berlin apartment rentals from the ImmoScout24 mobile API."""

    name = "immoscout"

    def search_page(self, page: int) -> SearchPage:
        """Return one result page (50 listings)."""
        response = self._client.post(
            f"{API}/search/list",
            params={**SEARCH_PARAMS, "pagenumber": page},
            headers={"User-Agent": SEARCH_USER_AGENT, "Content-Type": "application/json"},
            json={"supportedResultListTypes": [], "userData": {}},
        )
        body = response.json()
        try:
            items = [x["item"] for x in body["resultListItems"] if x["type"] == "EXPOSE_RESULT"]
        except (KeyError, TypeError) as exc:
            raise ParseError("unexpected ImmoScout search payload") from exc
        return SearchPage(
            stubs=[self._to_stub(item) for item in items],
            total_pages=body.get("numberOfPages"),
            total_results=body.get("totalResults"),
        )

    def fetch_detail(self, stub: ListingStub) -> ListingDetail:
        """Return the exposé with contact, ad and upsell sections removed."""
        response = self._client.get(
            f"{API}/expose/{stub.listing_id}", headers={"User-Agent": EXPOSE_USER_AGENT}
        )
        return ListingDetail(
            portal=self.name, listing_id=stub.listing_id, content=scrub_expose(response.json())
        )

    def _to_stub(self, item: dict[str, Any]) -> ListingStub:
        address = item.get("address") or {}
        values = [a.get("value", "") for a in item.get("attributes") or []]
        return ListingStub(
            portal=self.name,
            listing_id=str(item["id"]),
            url=EXPOSE_URL.format(id=item["id"]),
            summary={
                "title": item.get("title"),
                "address": address.get("line"),
                "lat": address.get("lat"),
                "lon": address.get("lon"),
                "total_rent": _first_with_unit(values, "€"),
                "area_m2": _first_with_unit(values, "m²"),
                "rooms": _first_with_unit(values, "Zi"),
                "is_private": item.get("isPrivate"),
                "is_project": item.get("isProject"),
                "is_new_object": item.get("isNewObject"),
                "energy_class": item.get("energyEfficiencyClass"),
            },
        )


def _first_with_unit(values: list[str], unit: str) -> float | None:
    return next((parse_german_number(v) for v in values if unit in v), None)


def scrub_expose(expose: dict[str, Any]) -> dict[str, Any]:
    """Remove personal data and irrelevant sections from an exposé payload."""
    sections = [s for s in expose.get("sections", []) if s.get("type") not in DROPPED_SECTION_TYPES]
    targeting = dict(expose.get("adTargetingParameters") or {})
    landlord_ref = next((targeting.pop(k) for k in LANDLORD_ID_KEYS if k in targeting), None)
    for key in LANDLORD_ID_KEYS:
        targeting.pop(key, None)
    return {
        "header": expose.get("header", {}),
        "sections": sections,
        "attributes": targeting,
        "tracking": (expose.get("tracking") or {}).get("parameters", {}),
        "landlord_hash": pseudonymise(landlord_ref),
    }
