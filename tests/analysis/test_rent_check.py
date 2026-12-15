from pathlib import Path

import pytest

from mietcheck.analysis.rent_check import RentCheckInput, check_rent
from mietcheck.domain.models import Region, Wohnlage
from mietcheck.geo.wohnlage_index import GeoMatch
from mietcheck.reference.loader import load_orientierungshilfe, load_table

REFERENCE = Path(__file__).resolve().parents[2] / "data" / "reference"


class StubIndex:
    """Address register that always answers with one fixed location."""

    def __init__(self, match: GeoMatch) -> None:
        self.match = match

    def resolve(self, address, lat=None, lon=None, raw_text=None):  # type: ignore[no-untyped-def]
        return self.match


@pytest.fixture(scope="module")
def engine():  # type: ignore[no-untyped-def]
    return (
        load_table(REFERENCE / "mietspiegel_2026.csv"),
        load_orientierungshilfe(REFERENCE / "spanneneinordnung_2026.yaml"),
    )


ADDRESS = StubIndex(GeoMatch("address", frozenset({Wohnlage.EINFACH}), frozenset({Region.WEST})))


def _flat(rent: float, **kwargs) -> RentCheckInput:  # type: ignore[no-untyped-def]
    return RentCheckInput("Holzmannstraße", "10", "12099", 60.0, 1910, rent, **kwargs)


def test_far_above_cap_is_definitely_over(engine) -> None:  # type: ignore[no-untyped-def]
    result = check_rent(_flat(1500.0), *engine, ADDRESS, {})  # type: ignore[arg-type]
    assert result.verdict == "definitely_over"
    assert result.p_over_cap == 1.0
    assert result.excess_min(_flat(1500.0)) > 0  # type: ignore[operator]
    assert result.ovm_p10 <= result.ovm_p50 <= result.ovm_p90  # type: ignore[operator]


def test_low_rent_is_compliant(engine) -> None:  # type: ignore[no-untyped-def]
    result = check_rent(_flat(300.0), *engine, ADDRESS, {})  # type: ignore[arg-type]
    assert result.verdict == "definitely_compliant"
    assert result.p_over_cap == 0.0


def test_known_features_narrow_the_interval(engine) -> None:  # type: ignore[no-untyped-def]
    open_ = check_rent(_flat(700.0), *engine, ADDRESS, {})  # type: ignore[arg-type]
    closed = check_rent(_flat(700.0, others_absent=True), *engine, ADDRESS, {})  # type: ignore[arg-type]
    assert open_.legal.ovm and closed.legal.ovm
    assert closed.legal.ovm.high - closed.legal.ovm.low < open_.legal.ovm.high - open_.legal.ovm.low


@pytest.mark.parametrize(
    ("year", "verdict"),
    [
        (2013, "definitely_over"),
        (2014, "possibly_exempt"),
        (2015, "exempt_new_build"),
        (2020, "exempt_new_build"),
        (2030, "exempt_new_build"),  # newer than the Mietspiegel
    ],
)
def test_new_buildings_are_not_reported_as_over(engine, year: int, verdict: str) -> None:  # type: ignore[no-untyped-def]
    flat = RentCheckInput("x", "1", "10115", 60.0, year, 3000.0)
    result = check_rent(flat, *engine, ADDRESS, {})  # type: ignore[arg-type]
    assert result.verdict == verdict
    assert (result.excess_min(flat) is None) == (verdict != "definitely_over")
