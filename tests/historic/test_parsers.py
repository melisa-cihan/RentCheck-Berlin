import json

from mietcheck.historic.parsers import parse_capture

PAGE_2015 = """
<ul>
<li data-item="result" data-obid="80015090" class="resultlist box">
  <span class="title"><span class="flag">NEU</span>
    <a href="/expose/80015090" title="Penthouse mit Terrasse">Penthouse mit Terrasse</a></span>
  <p class="address">
    <span class="street">Musterstr. 9, Charlottenburg (Charlottenburg), Berlin</span></p>
  <dl class="criteria"><dt class="title">Kaltmiete</dt><dd class="value"> 4.368 € </dd></dl>
  <dl class="criteria"><dt class="title">Wohnfläche</dt><dd class="value"> 312 m² </dd></dl>
  <dl class="criteria"><dt class="title">Zimmer</dt><dd class="value"> 5 <span>Zi.</span></dd></dl>
  <ul class="resultlist_criteria_secondary"><li>Balkon</li><li>Einbauküche</li></ul>
  <div class="contact"><span class="contact_person">Herr Max Muster</span>
    <span class="contact_company">Muster Immobilien GmbH</span></div>
</li>
</ul>
"""


def test_immoscout_2014_layout() -> None:
    [entry] = parse_capture("immoscout", PAGE_2015)

    assert entry["listing_id"] == "80015090"
    assert entry["title"] == "Penthouse mit Terrasse"
    assert entry["rent_cold"] == 4368.0
    assert entry["area_m2"] == 312.0
    assert entry["rooms"] == 5.0
    assert entry["tags"] == ["Balkon", "Einbauküche"]
    assert entry["is_new"] is True
    assert entry["has_company"] is True
    dumped = json.dumps(entry)
    assert "Muster Immobilien" not in dumped
    assert "Max Muster" not in dumped


def test_unknown_layout_returns_empty() -> None:
    assert parse_capture("immoscout", "<html><body>nothing</body></html>") == []
    assert parse_capture("unknown-source", PAGE_2015) == []


PAGE_2012 = """
<li class="is24-res-entry is24-highlighted" data-realestateid="67530313">
  <h3><a href="/expose/67530313"> Perfekte Wohnung ! </a></h3>
  <dl class="is24-res-details">
    <dt class="is24-c">Kaltmiete: </dt><dd class="is24-c">410 EUR</dd>
    <dt> Wohnfläche: </dt><dd>64,6 m²</dd><dt>Zimmer: </dt><dd>2 </dd>
  </dl>
  <p class="is24-address">Adamstr. 33, Spandau (Spandau), Berlin
    <span class="realEstateId is24-hide">67530313</span>
    <span class="address is24-hide">Adamstr. 33, Spandau (Spandau), Berlin</span></p>
</li>
"""

PAGE_2016 = """
<article data-item="result" data-obid="88582800" class="result-list-entry" data-listing-size="XL">
  <h5 class="result-list-entry__brand-title">Saniertes Loft</h5>
  <div class="result-list-entry__address">
    <span>Knobelsdorffstr. 15, Charlottenburg, Berlin</span></div>
  <div class="result-list-entry__criteria">
    <dl><dd>1.480 €</dd><dt>Kaltmiete</dt></dl>
    <dl><dd>96 m²</dd><dt>Wohnfläche</dt></dl>
    <dl><dd>3 <span>Zi.</span></dd><dt>Zi.</dt></dl>
  </div>
  <ul class="result-list-entry__secondary-criteria"><li>Einbauküche</li></ul>
  <div class="result-list-entry__realtor-data-container">
    <span class="block">Herr A. Beispiel</span><span class="block">Beispiel GmbH</span></div>
</article>
"""


def test_immoscout_2011_layout() -> None:
    [entry] = parse_capture("immoscout", PAGE_2012)
    assert entry["listing_id"] == "67530313"
    assert entry["address"] == "Adamstr. 33, Spandau (Spandau), Berlin"
    assert (entry["rent_cold"], entry["area_m2"], entry["rooms"]) == (410.0, 64.6, 2.0)


def test_immoscout_2016_layout_drops_contact() -> None:
    [entry] = parse_capture("immoscout", PAGE_2016)
    assert entry["listing_id"] == "88582800"
    assert (entry["rent_cold"], entry["area_m2"], entry["rooms"]) == (1480.0, 96.0, 3.0)
    assert entry["tags"] == ["Einbauküche"]
    assert entry["has_company"] is True
    assert "Beispiel" not in json.dumps(entry)


PAGE_2010 = """
<ol><li>
  <h3><a href="/expose/40658398?"> Ruhige Wohnung </a>
    <em class="is24-tag19">Balkon</em><em class="is24-tag52">Provisionsfrei</em></h3>
  <div><dl class="is24-res-details">
    <dt class="is24-c">Kaltmiete: </dt><dd class="is24-c">233.6 EUR</dd>
    <dt> Wohnfl&auml;che: </dt><dd>46.72 m&sup2;</dd><dt>Zimmer: </dt><dd>1.0 </dd>
  </dl>
  <p class="is24-address"><span class="realEstateId is24-hide">40658398</span>
    <span class="address is24-hide">Jadeweg 11 d, Spandau (Spandau), Berlin</span></p>
  </div>
</li></ol>
"""


def test_immoscout_2010_layout_uses_dot_decimals() -> None:
    [entry] = parse_capture("immoscout", PAGE_2010)
    assert entry["listing_id"] == "40658398"
    assert (entry["rent_cold"], entry["area_m2"], entry["rooms"]) == (233.6, 46.72, 1.0)
    assert entry["tags"] == ["Balkon", "Provisionsfrei"]
    assert entry["address"] == "Jadeweg 11 d, Spandau (Spandau), Berlin"


def test_decode_html_respects_meta_charset() -> None:
    from mietcheck.historic.wayback import decode_html

    latin = '<meta http-equiv="Content-Type" content="text/html; charset=ISO-8859-1">Wohnfläche'
    assert decode_html(latin.encode("latin-1")).endswith("Wohnfläche")
    assert decode_html("Wohnfläche".encode()) == "Wohnfläche"


def test_decode_html_falls_back_to_latin1() -> None:
    from mietcheck.historic.wayback import decode_html

    assert decode_html("<p>Wohnfläche</p>".encode("latin-1")) == "<p>Wohnfläche</p>"
