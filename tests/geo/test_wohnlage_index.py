import pandas as pd
import pytest

from mietcheck.domain.models import Region, Wohnlage
from mietcheck.geo.addresses import parse_address
from mietcheck.geo.wohnlage_index import WohnlageIndex

ROWS = [
    # strasse, hnr, plz, wol, stadtteil, lat, lon, ortsteil
    ("Teststraße", "001", "10115", "gut", "Ost", 52.5300, 13.3900, "Mitte"),
    ("Teststraße", "002A", "10115", "mittel", "Ost", 52.5301, 13.3901, "Mitte"),
    ("Ruhweg", "010", "13353", "einfach", "West", 52.5500, 13.3500, "Wedding"),
]


@pytest.fixture(scope="module")
def index() -> WohnlageIndex:
    frame = pd.DataFrame(
        ROWS, columns=["strasse", "hnr", "plz", "wol", "stadtteil", "lat", "lon", "ortsteil"]
    ).assign(bezname="Mitte", plr_name="PLR", plr_id="01")
    return WohnlageIndex(frame)


def test_exact_address(index: WohnlageIndex) -> None:
    match = index.resolve(parse_address("Teststr. 2a, 10115 Berlin"))
    assert match.precision == "address"
    assert match.wohnlagen == {Wohnlage.MITTEL}
    assert match.regions == {Region.OST}


def test_hidden_number_uses_street_set_not_coordinates(index: WohnlageIndex) -> None:
    match = index.resolve(parse_address("Teststraße xx, 10115 Berlin"), 52.5300, 13.3900)
    assert match.precision == "street"
    assert match.wohnlagen == {Wohnlage.GUT, Wohnlage.MITTEL}


def test_coordinates_snap_when_no_street(index: WohnlageIndex) -> None:
    match = index.resolve(parse_address("Berlin"), 52.55001, 13.35001)
    assert match.precision == "coordinates"
    assert match.wohnlagen == {Wohnlage.EINFACH}


def test_far_coordinates_do_not_snap(index: WohnlageIndex) -> None:
    assert index.resolve(parse_address(None), 52.60, 13.50).precision == "none"


def test_plz_and_ortsteil_fallbacks(index: WohnlageIndex) -> None:
    assert index.resolve(parse_address("10115 Berlin")).precision == "plz"
    match = index.resolve(parse_address(None), raw_text="Wedding (Wedding), Berlin")
    assert match.precision == "ortsteil"
    assert match.regions == {Region.WEST}
