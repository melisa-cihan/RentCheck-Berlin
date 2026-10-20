import numpy as np

from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.models import FlatQuery, Region, Wohnlage
from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.domain.probabilistic import probability_over_cap, simulate_ovm


def _query(features: dict[str, bool | None] | None = None, **kw: object) -> FlatQuery:
    base: dict[str, object] = {
        "area_m2": 60,
        "year_min": 1930,
        "year_max": 1930,
        "wohnlagen": {Wohnlage.MITTEL},
        "regions": {Region.WEST},
        "features": features or {},
    }
    base.update(kw)
    return FlatQuery.model_validate(base)


def test_all_known_is_deterministic(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    known = {fid: False for fid in hilfe.all_feature_ids()}
    samples = simulate_ovm(_query(known), table, hilfe, {}, n=200)
    cell = table.cell("mittel", 81)
    assert np.allclose(samples, cell.mean)


def test_unknown_features_stay_within_strict_bounds(
    table: MietspiegelTable, hilfe: Orientierungshilfe
) -> None:
    cell = table.cell("mittel", 81)
    samples = simulate_ovm(_query(), table, hilfe, {}, n=2000, seed=1)
    assert samples.min() >= cell.lower - 1e-9 and samples.max() <= cell.upper + 1e-9
    # with 1 % priors most groups stay neutral: the median is the table mean
    assert abs(np.median(samples) - cell.mean) < 0.01


def test_priors_shift_the_distribution(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    plus = {f.id: 0.9 for g in hilfe.groups.values() for f in g.plus}
    low = simulate_ovm(_query(), table, hilfe, {}, n=1000, seed=2)
    high = simulate_ovm(_query(), table, hilfe, plus, n=1000, seed=2)
    assert np.median(high) > np.median(low)


def test_same_seed_is_reproducible(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    a = simulate_ovm(_query(), table, hilfe, {"kue_einbaukueche": 0.5}, n=300, seed=5)
    b = simulate_ovm(_query(), table, hilfe, {"kue_einbaukueche": 0.5}, n=300, seed=5)
    assert np.array_equal(a, b)


def test_probability_over_cap() -> None:
    samples = np.array([8.0, 9.0, 10.0, 11.0])
    assert probability_over_cap(10.5, samples) == 0.5  # cap 8.8, 9.9, 11.0, 12.1
    assert probability_over_cap(10.0, np.array([])) is None


def test_no_cell_gives_empty(table: MietspiegelTable, hilfe: Orientierungshilfe) -> None:
    query = _query(year_min=1991, year_max=1992, wendewohnung=True, regions={Region.WEST})
    assert simulate_ovm(query, table, hilfe, {}).size == 0


def test_single_sample_with_several_candidate_cells(
    table: MietspiegelTable, hilfe: Orientierungshilfe
) -> None:
    # One draw, three Wohnlagen: two candidate cells receive no sample and are skipped.
    query = _query(wohnlagen=set(Wohnlage))
    samples = simulate_ovm(query, table, hilfe, {}, n=1)
    assert samples.shape == (1,) and np.isfinite(samples).all()
