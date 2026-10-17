"""Immowelt search result cards.

Exposé pages and the paging backend (``/serp-bff/search``) are protected by DataDome for plain
HTTP clients, and we do not work around bot protection. Only the server-rendered first result
page is available, so this adapter yields the ~30 most recent cards per run and no details.
"""

from __future__ import annotations

import re

from selectolax.lexbor import LexborHTMLParser, LexborNode

from mietcheck.collector.base import PortalAdapter
from mietcheck.collector.models import ListingStub, SearchPage
from mietcheck.collector.parsing import clean_text, parse_german_number

SEARCH_URL = "https://www.immowelt.de/suche/mieten/wohnung/berlin/berlin-10115/ad08de8634"
CARD = '[data-testid="serp-core-classified-card-testid"]'
_EXPOSE_ID = re.compile(r"/expose/([a-z0-9-]+)")
_ROOMS = re.compile(r"([\d,]+)\s*Zimmer")
_AREA = re.compile(r"([\d.,]+)\s*m²")
_FLOOR = re.compile(r"(\d+)\.\s*Geschoss|(Erdgeschoss)")
_PLZ = re.compile(r"\((1[0-4]\d{3})\)")
_TOTAL = re.compile(r"([\d.]+)\s+Angebote")


class ImmoweltAdapter(PortalAdapter):
    """Berlin rental flats from Immowelt search pages (no detail step)."""

    name = "immowelt"
    has_details = False

    def search_page(self, page: int) -> SearchPage:
        """Return the first result page; later pages are not reachable (see module docstring)."""
        if page > 1:
            return SearchPage(stubs=[], total_pages=1)
        html = self._client.get(SEARCH_URL).text
        stubs = [s for s in (self._to_stub(c) for c in LexborHTMLParser(html).css(CARD)) if s]
        total = _TOTAL.search(html)
        total_results = int(total.group(1).replace(".", "")) if total else None
        return SearchPage(stubs=stubs, total_pages=1, total_results=total_results)

    def _to_stub(self, card: LexborNode) -> ListingStub | None:
        link = card.css_first("a[href*='/expose/']")
        match = _EXPOSE_ID.search(link.attributes.get("href") or "") if link else None
        if not match:
            return None
        facts = _text(card, '[data-testid="cardmfe-description-box-text-test-id"]')
        price_text = _text(card, '[data-testid="cardmfe-price-testid"]')
        address = _text(card, '[data-testid="cardmfe-description-box-address"]')
        rooms, area, floor = _ROOMS.search(facts), _AREA.search(facts), _FLOOR.search(facts)
        plz = _PLZ.search(address)
        return ListingStub(
            portal=self.name,
            listing_id=match.group(1),
            url=f"https://www.immowelt.de/expose/{match.group(1)}",
            summary={
                "price": parse_german_number(price_text),
                "price_label": re.sub(r"[\d.,\s€]+", "", price_text) or None,
                "rooms": parse_german_number(rooms.group(1)) if rooms else None,
                "area_m2": parse_german_number(area.group(1)) if area else None,
                "floor": 0
                if floor and floor.group(2)
                else (int(floor.group(1)) if floor else None),
                "address": address,
                "plz": plz.group(1) if plz else None,
                "energy_class": _text(card, '[data-testid="card-mfe-energy-performance-class"]')
                or None,
                "tags": [
                    clean_text(t.text()) for t in card.css('[data-testid="cardmfe-tag-testid"]')
                ],
                "teaser": _text(card, '[data-testid="cardmfe-description-text-test-id"]'),
                "has_publisher": card.css_first('[data-testid^="cardmfe-agency-publisher"]')
                is not None,
            },
        )


def _text(node: LexborNode, selector: str) -> str:
    found = node.css_first(selector)
    return clean_text(found.text()) if found else ""
