import json
from collections.abc import Callable

import httpx

from mietcheck.collector.adapters.immowelt import ImmoweltAdapter
from mietcheck.collector.adapters.inberlinwohnen import InBerlinWohnenAdapter
from mietcheck.collector.adapters.kleinanzeigen import KleinanzeigenAdapter
from mietcheck.collector.http import PoliteClient
from mietcheck.collector.models import ListingStub

KA_SEARCH = """
<article data-adid="42" data-href="/s-anzeige/schoene-wohnung/42-203-1">
  <script type="application/ld+json">{"title": "Schöne Wohnung"}</script>
  <div>10115 Mitte</div><p>Teaser</p><span>60,5 m² · 2 Zi.</span><b>950 €</b>
</article>
"""
KA_DETAIL = """
<h1 id="viewad-title">Schöne Wohnung</h1><h2 id="viewad-price">950 €</h2>
<span id="viewad-locality">10115 Berlin - Mitte</span><span id="street-address">Musterstr. 1,</span>
<ul><li class="addetailslist--detail">Wohnfläche
  <span class="addetailslist--detail--value">60,5 m²</span></li></ul>
<li class="checktag">Balkon</li>
<p id="viewad-description-text">Helle Altbauwohnung</p>
<div id="viewad-contact">Max Mustermann Gewerblicher Nutzer</div>
"""
IW_SEARCH = """
<p>6.323 Angebote</p>
<div data-testid="serp-core-classified-card-testid">
  <a href="https://www.immowelt.de/expose/abc-123"></a>
  <div data-testid="cardmfe-agency-publisher-xl-test-id">Some Agent</div>
  <div data-testid="cardmfe-description-box-text-test-id">2 Zimmer · 59,5 m² · 5. Geschoss</div>
  <div data-testid="cardmfe-price-testid">1.349 €Kaltmiete</div>
  <div data-testid="cardmfe-description-box-address">Musterstr. 1, Friedenau, Berlin (12159)</div>
</div>
"""


def _ibw_page() -> str:
    item = {
        "id": 7,
        "deeplink": "https://www.gewobag.de/x",
        "title": "WBS erforderlich",
        "rentNet": "551,60",
        "area": "63,96",
        "constructionYear": "1930",
        "company": [{"intern": "gewobag"}, {"s": "arr"}],
        "address": [{"street": "Teststr.", "zipCode": "13359", "lat": "52.5"}, {"s": "arr"}],
    }
    listing = json.dumps({"data": {"item": [item, {"s": "arr"}]}})
    index = json.dumps({"data": {"itemIds": [[1, 2, 3, 4, 5], {"s": "arr"}], "itemsPerPage": 2}})
    return f"<div wire:snapshot='{listing}'></div><div wire:snapshot='{index}'></div>"


def _client(make_client: Callable[..., PoliteClient], body: str) -> PoliteClient:
    return make_client(lambda request: httpx.Response(200, text=body))


def test_kleinanzeigen_search_and_detail(make_client: Callable[..., PoliteClient]) -> None:
    stub = KleinanzeigenAdapter(_client(make_client, KA_SEARCH)).search_page(1).stubs[0]
    assert stub.listing_id == "42"
    assert stub.summary == {
        "title": "Schöne Wohnung",
        "price": 950.0,
        "area_m2": 60.5,
        "rooms": 2.0,
        "plz": "10115",
        "is_top_ad": False,
    }

    detail = KleinanzeigenAdapter(_client(make_client, KA_DETAIL)).fetch_detail(stub)
    assert detail.content["details"] == {"Wohnfläche": "60,5 m²"}
    assert detail.content["tags"] == ["Balkon"]
    assert detail.content["street"] == "Musterstr. 1"
    assert detail.content["commercial"] is True
    assert "Mustermann" not in json.dumps(detail.content)


def test_immowelt_card_without_publisher_name(make_client: Callable[..., PoliteClient]) -> None:
    page = ImmoweltAdapter(_client(make_client, IW_SEARCH)).search_page(1)
    summary = page.stubs[0].summary
    assert page.total_results == 6323
    assert summary["price"] == 1349.0
    assert summary["price_label"] == "Kaltmiete"
    assert (summary["rooms"], summary["area_m2"], summary["floor"]) == (2.0, 59.5, 5)
    assert summary["plz"] == "12159"
    assert "Some Agent" not in json.dumps(summary)
    assert ImmoweltAdapter(_client(make_client, IW_SEARCH)).search_page(2).stubs == []


def test_inberlinwohnen_reads_livewire_snapshots(make_client: Callable[..., PoliteClient]) -> None:
    page = InBerlinWohnenAdapter(_client(make_client, _ibw_page())).search_page(1)
    summary = page.stubs[0].summary
    assert page.total_pages == 3
    assert summary["rent_net_eur"] == 551.6
    assert summary["company"] == "gewobag"
    assert summary["plz"] == "13359"
    assert summary["wbs_hint"] is True


def test_adapters_without_details_return_none(make_client: Callable[..., PoliteClient]) -> None:
    stub = ListingStub(portal="immowelt", listing_id="x", url="u")
    assert ImmoweltAdapter(_client(make_client, "")).fetch_detail(stub) is None
