import pytest

from mietcheck.geo.addresses import (
    locality_candidates,
    normalize_number,
    normalize_street,
    parse_address,
)


@pytest.mark.parametrize(
    ("text", "street", "number", "plz"),
    [
        ("Lindenstraße 28d, 12555 Berlin, Köpenick", "Lindenstraße", "28d", "12555"),
        ("Holzmannstr. xx, 12099 Tempelhof, Berlin", "Holzmannstr.", None, "12099"),
        ("Am Hamburger Bahnhof 1A, 10557 Berlin - Mitte", "Am Hamburger Bahnhof", "1A", "10557"),
        ("Friedenauer Höhe 14, Friedenau, Berlin (12159)", "Friedenauer Höhe", "14", "12159"),
        ("Milastr. 2, Prenzlauer Berg (Prenzlauer Berg), Berlin", "Milastr.", "2", None),
        ("Schöneberg (Schöneberg), Berlin", None, None, None),
        ("12681 Berlin", None, None, "12681"),
        ("Karl-Marx-Allee 12-14, 10243 Berlin", "Karl-Marx-Allee", "12", "10243"),
        (None, None, None, None),
    ],
)
def test_parse_address(
    text: str | None, street: str | None, number: str | None, plz: str | None
) -> None:
    parsed = parse_address(text)
    assert (parsed.street, parsed.number, parsed.plz) == (street, number, plz)


def test_normalisation_matches_official_spelling() -> None:
    assert normalize_street("Holzmannstr.") == normalize_street("Holzmannstraße")
    assert normalize_street("Müllerstraße") == "muellerstrasse"
    assert normalize_number("28d") == "028D"
    assert normalize_number("1 A") == "001A"


def test_locality_candidates() -> None:
    assert locality_candidates("Schöneberg (Schöneberg), Berlin") == ["Schöneberg"]
    assert locality_candidates("10557 Berlin - Mitte") == ["Mitte"]
    assert locality_candidates(None) == []
