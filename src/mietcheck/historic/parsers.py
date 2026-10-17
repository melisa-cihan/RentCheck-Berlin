"""Parsers for archived portal pages.

Each parser takes the HTML of one archived search-result page and returns the listings on it
as plain dicts, with contact persons removed. Layouts differ by era; a parser returns an empty
list when the page is not in its layout, so ``parse_capture`` can try them in order.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from selectolax.lexbor import LexborHTMLParser, LexborNode

from mietcheck.collector.parsing import clean_text, parse_german_number, pseudonymise

HistoricParser = Callable[[LexborHTMLParser], list[dict[str, Any]]]
CRITERIA_FIELDS = {
    "kaltmiete": "rent_cold",
    "warmmiete": "rent_warm",
    "wohnfläche": "area_m2",
    "zimmer": "rooms",
    "zi.": "rooms",
}


_DOT_DECIMAL = re.compile(r"\d+(?:\.\d+)?")


def parse_dot_decimal(text: str | None) -> float | None:
    """Parse numbers printed with a decimal point ("233.6 EUR"), as in the 2010-11 layout."""
    match = _DOT_DECIMAL.search(text or "")
    return float(match.group()) if match else None


def _criteria(
    dl_nodes: list[LexborNode],
    parse_number: Callable[[str | None], float | None] = parse_german_number,
) -> dict[str, float | None]:
    """Read label/value pairs from ``<dl>`` blocks, whatever the dt/dd order."""
    values: dict[str, float | None] = {}
    for dl in dl_nodes:
        labels, numbers = dl.css("dt"), dl.css("dd")
        for label, value in zip(labels, numbers, strict=False):
            field = CRITERIA_FIELDS.get(clean_text(label.text()).rstrip(":").lower())
            if field:
                values[field] = parse_number(value.text())
    return values


def _text(node: LexborNode, selector: str) -> str | None:
    found = node.css_first(selector)
    return clean_text(found.text()) or None if found else None


def _company_fields(company_name: str | None) -> dict[str, Any]:
    return {"landlord_hash": pseudonymise(company_name), "has_company": bool(company_name)}


def immoscout_resultlist_2010(tree: LexborHTMLParser) -> list[dict[str, Any]]:
    """ImmoScout24 result list, unclassed ``ol > li`` layout with dot decimals (2010-2011)."""
    entries = []
    for node in tree.css("ol > li"):
        listing_id = _text(node, "span.realEstateId")
        details = node.css("dl.is24-res-details")
        if not listing_id or not details:
            continue
        entries.append(
            {
                "listing_id": listing_id,
                "title": _text(node, "h3 a"),
                "address": _text(node, "span.address"),
                "tags": [clean_text(em.text()) for em in node.css("h3 em")],
                **_criteria(details, parse_dot_decimal),
            }
        )
    return entries


def immoscout_resultlist_2011(tree: LexborHTMLParser) -> list[dict[str, Any]]:
    """ImmoScout24 result list, ``li.is24-res-entry`` layout (approx. 2012-2013)."""
    entries = []
    for node in tree.css("li.is24-res-entry[data-realestateid]"):
        entries.append(
            {
                "listing_id": node.attributes.get("data-realestateid"),
                "title": _text(node, "h3 a"),
                "address": _text(node, "span.address") or _text(node, "p.is24-address"),
                "tags": [clean_text(li.text()) for li in node.css(".is24-res-features li")],
                "is_highlighted": "is24-highlighted" in (node.attributes.get("class") or ""),
                **_criteria(node.css("dl.is24-res-details")),
            }
        )
    return entries


def immoscout_resultlist_2014(tree: LexborHTMLParser) -> list[dict[str, Any]]:
    """ImmoScout24 result list, ``li[data-obid]`` layout (approx. 2014-2015)."""
    entries = []
    for node in tree.css("li[data-obid]"):
        title_link = node.css_first(".title a[title]") or node.css_first("a[title]")
        entries.append(
            {
                "listing_id": node.attributes.get("data-obid"),
                "title": clean_text(title_link.attributes.get("title")) if title_link else None,
                "address": _text(node, ".street"),
                "tags": [
                    clean_text(li.text()) for li in node.css(".resultlist_criteria_secondary li")
                ],
                "is_new": node.css_first(".flag") is not None,
                **_criteria(node.css("dl.criteria")),
                **_company_fields(_text(node, ".contact_company")),
            }
        )
    return entries


def immoscout_resultlist_2016(tree: LexborHTMLParser) -> list[dict[str, Any]]:
    """ImmoScout24 result list, ``article[data-obid].result-list-entry`` layout (2016+)."""
    entries = []
    for node in tree.css("article.result-list-entry[data-obid]"):
        realtor = node.css(".result-list-entry__realtor-data-container span.block")
        company = clean_text(realtor[-1].text()) if len(realtor) > 1 else None
        entries.append(
            {
                "listing_id": node.attributes.get("data-obid"),
                "title": _text(node, ".result-list-entry__brand-title"),
                "address": _text(node, ".result-list-entry__address"),
                "tags": [
                    clean_text(li.text())
                    for li in node.css(".result-list-entry__secondary-criteria li")
                ],
                "listing_size": node.attributes.get("data-listing-size"),
                **_criteria(node.css(".result-list-entry__criteria dl")),
                **_company_fields(company),
            }
        )
    return entries


PARSERS: dict[str, list[HistoricParser]] = {
    "immoscout": [
        immoscout_resultlist_2014,
        immoscout_resultlist_2016,
        immoscout_resultlist_2011,
        immoscout_resultlist_2010,
    ],
}


def parse_capture(source: str, html: str) -> list[dict[str, Any]]:
    """Run the parsers registered for ``source`` until one recognises the page."""
    tree = LexborHTMLParser(html)
    for parser in PARSERS.get(source, []):
        entries = [e for e in parser(tree) if e.get("listing_id")]
        if entries:
            return entries
    return []
