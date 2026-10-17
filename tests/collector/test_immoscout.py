import json
from collections.abc import Callable

import httpx

from mietcheck.collector.adapters.immoscout import ImmoScoutAdapter, scrub_expose
from mietcheck.collector.http import PoliteClient

SEARCH_PAYLOAD = {
    "totalResults": 2,
    "numberOfPages": 1,
    "resultListItems": [
        {
            "type": "EXPOSE_RESULT",
            "item": {
                "id": "111",
                "title": "Altbau mit Balkon",
                "address": {"line": "Musterstr. 1, 10115 Berlin, Mitte", "lat": 52.5, "lon": 13.4},
                "attributes": [{"value": "1.200 €"}, {"value": "60 m²"}, {"value": "2 Zi."}],
                "isPrivate": True,
            },
        },
        {"type": "ADVERTISEMENT", "item": {}},
    ],
}

EXPOSE_PAYLOAD = {
    "header": {"id": "111"},
    "sections": [
        {"type": "TOP_ATTRIBUTES", "attributes": [{"label": "Kaltmiete", "text": "900 €"}]},
        {"type": "AGENTS_INFO", "name": "Frau X. Beispiel"},
        {"type": "CONTACT", "contactData": {"agent": {"name": "Frau X. Beispiel"}}},
    ],
    "contact": {"contactData": {"agent": {"name": "Frau X. Beispiel"}}},
    "adTargetingParameters": {"obj_baseRent": "900", "obj_cId": "4711", "obj_cwId": "001.1"},
    "tracking": {"parameters": {"obj_baseRent": 900}},
}


def test_search_page_parses_expose_items_only(
    make_client: Callable[..., PoliteClient],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.params["geocodes"] == "/de/berlin/berlin"
        return httpx.Response(200, json=SEARCH_PAYLOAD)

    page = ImmoScoutAdapter(make_client(handler)).search_page(1)

    assert [s.listing_id for s in page.stubs] == ["111"]
    summary = page.stubs[0].summary
    assert summary["total_rent"] == 1200.0
    assert summary["area_m2"] == 60.0
    assert summary["rooms"] == 2.0
    assert page.total_pages == 1


def test_scrub_expose_removes_personal_data() -> None:
    scrubbed = scrub_expose(EXPOSE_PAYLOAD)

    dumped = json.dumps(scrubbed)
    assert "Beispiel" not in dumped
    assert "4711" not in dumped
    assert "001.1" not in dumped
    assert scrubbed["landlord_hash"] is not None
    assert scrubbed["attributes"] == {"obj_baseRent": "900"}
    assert [s["type"] for s in scrubbed["sections"]] == ["TOP_ATTRIBUTES"]
