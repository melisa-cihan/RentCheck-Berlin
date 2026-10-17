"""Kleinanzeigen (category 203 "Mietwohnungen", Berlin)."""

from __future__ import annotations

import json
import re
from typing import Any

from selectolax.lexbor import LexborHTMLParser, LexborNode

from mietcheck.collector.base import PortalAdapter
from mietcheck.collector.models import ListingDetail, ListingStub, SearchPage
from mietcheck.collector.parsing import clean_text, parse_german_number

BASE = "https://www.kleinanzeigen.de"
SEARCH_URL = BASE + "/s-wohnung-mieten/berlin/sortierung:neuste/seite:{page}/c203l3331"
MAX_PAGES = 50  # the portal stops paginating after 50 pages
_AREA = re.compile(r"([\d.,]+)\s*m²")
_ROOMS = re.compile(r"([\d,]+)\s*Zi\.")
_PRICE = re.compile(r"Zi\.\s*([\d.]+(?:,\d+)?)\s*€")
_PLZ = re.compile(r"\b(1[0-4]\d{3})\b")
_COMMERCIAL_MARKERS = ("Gewerblicher Nutzer", "Gewerblicher Anbieter")


class KleinanzeigenAdapter(PortalAdapter):
    """Berlin rental flats from Kleinanzeigen (HTML)."""

    name = "kleinanzeigen"
    stateless_http = True

    def search_page(self, page: int) -> SearchPage:
        """Return one result page (~25 listings)."""
        html = self._client.get(SEARCH_URL.format(page=page)).text
        tree = LexborHTMLParser(html)
        stubs = [self._to_stub(a) for a in tree.css("article[data-adid]")]
        return SearchPage(stubs=stubs, total_pages=MAX_PAGES)

    def fetch_detail(self, stub: ListingStub) -> ListingDetail:
        """Return detail attributes, tags and description; seller identity is not kept."""
        tree = LexborHTMLParser(self._client.get(stub.url).text)
        return ListingDetail(
            portal=self.name, listing_id=stub.listing_id, content=parse_detail(tree)
        )

    @staticmethod
    def detail_is_complete(detail: ListingDetail) -> bool:
        """The attribute list is missing when the portal serves an unknown page variant."""
        return bool(detail.content.get("details"))

    def _to_stub(self, article: LexborNode) -> ListingStub:
        # The card markup uses generated utility classes only, so fields are read from the
        # embedded JSON-LD (title) and the card text (facts), not from CSS selectors.
        text = clean_text(article.text(deep=True, separator=" "))
        area, rooms, price = _AREA.search(text), _ROOMS.search(text), _PRICE.search(text)
        plz = _PLZ.search(text)
        return ListingStub(
            portal=self.name,
            listing_id=article.attributes["data-adid"] or "",
            url=BASE + (article.attributes.get("data-href") or ""),
            summary={
                "title": _jsonld_title(article),
                "price": parse_german_number(price.group(1)) if price else None,
                "area_m2": parse_german_number(area.group(1)) if area else None,
                "rooms": parse_german_number(rooms.group(1)) if rooms else None,
                "plz": plz.group(1) if plz else None,
                "is_top_ad": text.startswith("TOP"),
            },
        )


def _jsonld_title(article: LexborNode) -> str | None:
    script = article.css_first('script[type="application/ld+json"]')
    if not script:
        return None
    try:
        return clean_text(json.loads(script.text()).get("title"))
    except (json.JSONDecodeError, AttributeError):
        return None


def _node_text(tree: LexborHTMLParser, selector: str) -> str | None:
    node = tree.css_first(selector)
    return clean_text(node.text()) if node else None


def parse_detail(tree: LexborHTMLParser) -> dict[str, Any]:
    """Extract the structured parts of a Kleinanzeigen ad page."""
    details: dict[str, str] = {}
    for item in tree.css("li.addetailslist--detail"):
        value_node = item.css_first(".addetailslist--detail--value")
        value = clean_text(value_node.text()) if value_node else ""
        label = clean_text(item.text()).removesuffix(value).strip()
        details[label] = value
    description_node = tree.css_first("#viewad-description-text")
    seller_text = _node_text(tree, "#viewad-contact") or ""
    return {
        "title": _node_text(tree, "#viewad-title"),
        "price": _node_text(tree, "#viewad-price"),
        "locality": _node_text(tree, "#viewad-locality"),
        "street": (_node_text(tree, "#street-address") or "").rstrip(","),
        "posted": _node_text(tree, "#viewad-extra-info"),
        "details": details,
        "tags": [clean_text(t.text()) for t in tree.css("li.checktag")],
        "description": description_node.text(separator="\n").strip() if description_node else None,
        "commercial": any(m in seller_text for m in _COMMERCIAL_MARKERS),
    }
