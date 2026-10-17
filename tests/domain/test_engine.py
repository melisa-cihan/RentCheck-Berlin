from hypothesis import given
from hypothesis import strategies as st

from mietcheck.domain.legal import RentClass, classify, legal_rent
from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.models import FlatQuery, Region, Wohnlage
from mietcheck.domain.orientierungshilfe import (
    EnergyInput,
    Orientierungshilfe,
    group_score_range,
    ovm_interval,
    place_in_span,
)
from mietcheck.reference.loader import load_orientierungshilfe, load_table
from tests.domain.conftest import REFERENCE


def _known_features(hilfe: Orientierungshilfe, true: set[str] = frozenset()) -> dict[str, bool]:
    return {fid: fid in true for fid in hilfe.all_feature_ids()}


def _query(**kwargs: object) -> FlatQuery:
    base: dict[str, object] = {"area_m2": 60, "year_min": 1930, "year_max": 1930}
    base.update(kwargs)
    return FlatQuery.model_validate(base)


# --- worked examples printed in the brochure ----------------------------------------------


def test_brochure_row_example_einfach_1910_80m2(table: MietspiegelTable) -> None:
    query = _query(area_m2=80, year_min=1910, year_max=1910, wohnlagen={Wohnlage.EINFACH})
    assert [c.row for c in table.candidates(query)] == [10]


def test_brochure_row_example_gut_1987_west_65m2(table: MietspiegelTable) -> None:
    query = _query(
        area_m2=65, year_min=1987, year_max=1987, wohnlagen={Wohnlage.GUT}, regions={Region.WEST}
    )
    assert [c.row for c in table.candidates(query)] == [161]


def test_brochure_span_example_row_81(table: MietspiegelTable) -> None:
    cell = table.cell("mittel", 81)
    # 3 groups positive, 2 negative -> net +1 -> 7.30 + 0.2 * (9.55 - 7.30) = 7.75
    assert round(place_in_span(cell, 1, 0.2), 2) == 7.75


# --- span placement -------------------------------------------------------------------------


def test_all_features_known_and_false_gives_mean(
    table: MietspiegelTable, hilfe: Orientierungshilfe
) -> None:
    cell = table.cell("mittel", 81)
    interval = ovm_interval(cell, hilfe, _known_features(hilfe), EnergyInput(kwh=130))
    assert interval.low == interval.high == cell.mean


def test_all_unknown_spans_full_range(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    cell = table.cell("mittel", 81)
    interval = ovm_interval(cell, hilfe, {}, EnergyInput())
    assert round(interval.low, 2) == cell.lower
    assert round(interval.high, 2) == cell.upper


def test_simple_majority_within_group(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    cell = table.cell("mittel", 81)
    group = hilfe.groups["kueche"]
    values = _known_features(hilfe, {"kue_einbaukueche", "kue_dunstabzug", "kue_keine_spuele"})
    assert group_score_range(group, values, cell) == (1, 1)
    values = _known_features(hilfe, {"kue_einbaukueche", "kue_keine_spuele"})
    assert group_score_range(group, values, cell) == (0, 0)


def test_period_restriction_ignores_feature(
    table: MietspiegelTable, hilfe: Orientierungshilfe
) -> None:
    new_cell = table.cell("mittel", 128)  # 2020-2024
    group = hilfe.groups["gebaeude"]
    values = _known_features(hilfe, {"geb_aufzug_unter_5og"})  # not for periods from 2010
    assert group_score_range(group, values, new_cell) == (0, 0)


def test_energy_value_sets_checkboxes(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    cell = table.cell("mittel", 81)
    features = _known_features(hilfe)
    assert ovm_interval(cell, hilfe, features, EnergyInput(kwh=240)).low < cell.mean
    assert ovm_interval(cell, hilfe, features, EnergyInput(kwh=90)).low > cell.mean
    monument = EnergyInput(kwh=240, monument=True)
    assert ovm_interval(cell, hilfe, features, monument).low == cell.mean


def test_insulation_and_energy_are_alternatives(
    table: MietspiegelTable, hilfe: Orientierungshilfe
) -> None:
    cell = table.cell("mittel", 81)
    group = hilfe.groups["gebaeude"]
    # insulation (+1) together with one energy box (+1) counts once, outweighed by two minus
    values = _known_features(
        hilfe,
        {
            "geb_waermedaemmung_zusaetzlich",
            "geb_energie_lt_120",
            "geb_kein_keller",
            "geb_seitenfluegel",
        },
    )
    assert group_score_range(group, values, cell) == (-1, -1)


@given(st.data())
def test_adding_positive_feature_never_lowers_ovm(data: st.DataObject) -> None:
    table = load_table(REFERENCE / "mietspiegel_2026.csv")
    hilfe = load_orientierungshilfe(REFERENCE / "spanneneinordnung_2026.yaml")
    cell = data.draw(st.sampled_from(table.cells))
    ids = sorted(hilfe.all_feature_ids())
    values = {fid: data.draw(st.sampled_from([True, False, None]), label=fid) for fid in ids[:40]}
    plus_ids = [f.id for g in hilfe.groups.values() for f in g.plus if f.kind != "energy"]
    added = data.draw(st.sampled_from(plus_ids))
    before = ovm_interval(cell, hilfe, values, EnergyInput())
    after = ovm_interval(cell, hilfe, {**values, added: True}, EnergyInput())
    assert after.low >= before.low - 1e-9
    assert after.high >= before.high - 1e-9


# --- uncertainty and scope ----------------------------------------------------------------


def test_unknown_wohnlage_widens_interval(
    table: MietspiegelTable, hilfe: Orientierungshilfe
) -> None:
    known = legal_rent(_query(wohnlagen={Wohnlage.MITTEL}), table, hilfe)
    unknown = legal_rent(_query(), table, hilfe)
    assert known.ovm and unknown.ovm
    assert unknown.ovm.low <= known.ovm.low and unknown.ovm.high >= known.ovm.high
    assert len(unknown.cells) == 3


def test_region_matters_only_for_1973_to_1990(table: MietspiegelTable) -> None:
    east = _query(year_min=1980, year_max=1980, regions={Region.OST}, wohnlagen={Wohnlage.MITTEL})
    both = _query(year_min=1980, year_max=1980, wohnlagen={Wohnlage.MITTEL})
    assert {c.period for c in table.candidates(east)} == {"1973 bis 1990 Ost"}
    assert {c.period for c in table.candidates(both)} == {"1973 bis 1990 Ost", "1973 bis 1985 West"}


def test_wendewohnung_goes_to_ost_period(table: MietspiegelTable) -> None:
    wende = _query(
        year_min=1992,
        year_max=1992,
        regions={Region.OST},
        wendewohnung=True,
        wohnlagen={Wohnlage.MITTEL},
    )
    no_wende = wende.model_copy(update={"wendewohnung": False})
    assert {c.period for c in table.candidates(wende)} == {"1973 bis 1990 Ost"}
    assert {c.period for c in table.candidates(no_wende)} == {"1991 bis 2001"}


def test_built_2025_out_of_scope(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    result = legal_rent(_query(year_min=2025, year_max=2025), table, hilfe)
    assert not result.in_scope
    assert classify(1500, 60, result).rent_class is RentClass.NOT_ASSESSABLE


def test_reduced_equipment_deduction(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    full = legal_rent(
        _query(wohnlagen={Wohnlage.MITTEL}, features=_known_features(hilfe), energy_kwh=130),
        table,
        hilfe,
    )
    reduced = legal_rent(
        _query(
            wohnlagen={Wohnlage.MITTEL},
            features=_known_features(hilfe),
            energy_kwh=130,
            full_equipment=False,
        ),
        table,
        hilfe,
    )
    assert full.ovm and reduced.ovm
    assert round(full.ovm.low - reduced.ovm.low, 2) == 0.33


# --- classification -------------------------------------------------------------------------


def test_classification_tiers(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    result = legal_rent(_query(wohnlagen={Wohnlage.MITTEL}, area_m2=60), table, hilfe)
    assert result.ovm and result.exempt_new_build is False
    cap_high = result.ovm.high * 1.10 * 60
    cap_low = result.ovm.low * 1.10 * 60
    assert classify(cap_high + 1, 60, result).rent_class is RentClass.DEFINITELY_OVER
    assert classify(cap_low - 1, 60, result).rent_class is RentClass.DEFINITELY_COMPLIANT
    middle = classify((cap_low + cap_high) / 2, 60, result)
    assert middle.rent_class is RentClass.POSSIBLY_OVER
    assert middle.excess_eur_month and middle.excess_eur_month.low == 0


def test_severity_levels(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    result = legal_rent(_query(wohnlagen={Wohnlage.MITTEL}), table, hilfe)
    assert result.ovm
    usury = classify(result.ovm.high * 1.6 * 60, 60, result)
    assert usury.severity == "mietwucher"


def test_new_build_2016_exempt(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    result = legal_rent(_query(year_min=2016, year_max=2016), table, hilfe)
    assert result.in_scope and result.exempt_new_build is True
    assert classify(3000, 60, result).rent_class is RentClass.NOT_ASSESSABLE


# --- edge cases -----------------------------------------------------------------------------


def test_invalid_queries_rejected() -> None:
    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        _query(year_min=2000, year_max=1990)
    with pytest.raises(ValidationError):
        _query(wohnlagen=set())


def test_table_errors(table: MietspiegelTable) -> None:
    import pytest

    with pytest.raises(ValueError, match="empty"):
        MietspiegelTable([])
    with pytest.raises(KeyError):
        table.cell("mittel", 1)


def test_year_2014_exemption_unknown(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    result = legal_rent(_query(year_min=2014, year_max=2014), table, hilfe)
    assert result.exempt_new_build is None
    assert classify(2000, 60, result).rent_class is RentClass.NOT_ASSESSABLE


def test_no_matching_cell(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    # a Wendewohnung (East only) in a flat known to be in the West cannot be placed
    query = _query(year_min=1991, year_max=1992, wendewohnung=True, regions={Region.WEST})
    result = legal_rent(query, table, hilfe)
    assert not result.in_scope
    assert result.reasons_out_of_scope == ["no matching Mietspiegel cell"]


def test_decentral_hot_water_adds_surcharge(
    table: MietspiegelTable, hilfe: Orientierungshilfe
) -> None:
    cell = table.cell("mittel", 81)
    features = _known_features(hilfe)
    # 130 kWh is neutral; +20 kWh for decentral hot water crosses the 145 threshold
    with_hot_water = ovm_interval(cell, hilfe, features, EnergyInput(kwh=130))
    without = ovm_interval(cell, hilfe, features, EnergyInput(kwh=130, includes_hot_water=False))
    assert with_hot_water.low == cell.mean
    assert without.low < cell.mean


def test_online_tool_mode_ignores_period_restrictions(
    table: MietspiegelTable, hilfe: Orientierungshilfe
) -> None:
    new_cell = table.cell("einfach", 64)  # 2016-2019
    values = _known_features(hilfe, {"kue_hochwertiger_boden"})  # brochure: only up to 2009
    brochure = ovm_interval(new_cell, hilfe, values, EnergyInput(kwh=130))
    online = ovm_interval(
        new_cell, hilfe.model_copy(update={"enforce_periods": False}), values, EnergyInput(kwh=130)
    )
    assert brochure.low == new_cell.mean
    assert online.low > new_cell.mean
