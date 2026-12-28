from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy.stats import CensoredData
from scipy.stats import logrank as scipy_logrank

from mietcheck.analysis.probabilistic import add_probabilistic
from mietcheck.analysis.robustness import (
    HIDDEN_FLAW,
    _weighted_median,
    buildings,
    duplicate_conflicts,
    logrank,
    prior_scenarios,
    rerun,
    share_interval,
    year_outcomes,
)
from mietcheck.analysis.time_on_market import kaplan_meier, median_days
from mietcheck.domain.models import FlatQuery, Region, Wohnlage
from mietcheck.reference.loader import load_orientierungshilfe, load_table

REFERENCE = Path(__file__).resolve().parents[2] / "data" / "reference"


@pytest.fixture(scope="module")
def engine():  # type: ignore[no-untyped-def]
    return (
        load_table(REFERENCE / "mietspiegel_2026.csv"),
        load_orientierungshilfe(REFERENCE / "spanneneinordnung_2026.yaml"),
    )


@pytest.fixture(scope="module")
def online() -> pd.DataFrame:
    """300 flats; those over the limit stay online longer, one in five is still online."""
    rng = np.random.default_rng(1)
    over = rng.random(300) < 0.6
    return pd.DataFrame(
        {
            "days": rng.exponential(np.where(over, 10, 4)).round(1),
            "offline": rng.random(300) < 0.8,
            "prob_class": np.where(over, "likely_over", "likely_compliant"),
        }
    )


def test_logrank_matches_scipy(online: pd.DataFrame) -> None:
    def sample(name: str) -> CensoredData:
        group = online[online["prob_class"] == name]
        return CensoredData(
            uncensored=group.loc[group["offline"], "days"],
            right=group.loc[~group["offline"], "days"],
        )

    result = logrank(online)
    expected = scipy_logrank(sample("likely_over"), sample("likely_compliant")).pvalue
    assert result["p"] == pytest.approx(expected, rel=1e-6)
    assert result["hazard_ratio"] < 1  # flats over the limit go offline more slowly


def test_stratified_logrank_compares_within_strata_only(online: pd.DataFrame) -> None:
    same = logrank(online, pd.Series("one landlord", index=online.index))
    assert same == logrank(online)
    nothing_to_compare = logrank(online, online["prob_class"])
    assert nothing_to_compare["n"] == 0
    assert np.isnan(nothing_to_compare["p"])


def test_weighted_median_equals_kaplan_meier_median(online: pd.DataFrame) -> None:
    data = online.sort_values("days")
    median = _weighted_median(
        data["days"].to_numpy(float), data["offline"].to_numpy(float), np.ones(len(data))
    )
    assert median == median_days(kaplan_meier(data["days"], data["offline"]))


def test_interval_is_wider_when_flats_of_a_building_are_alike() -> None:
    over = pd.Series([True] * 50 + [False] * 50)
    single = share_interval(over, pd.Series(range(100)))
    grouped = share_interval(over, pd.Series(np.repeat(range(10), 10)))
    assert single[0] < 0.5 < single[1]
    assert grouped[1] - grouped[0] > single[1] - single[0]


def test_only_exact_addresses_share_a_building() -> None:
    flats = pd.DataFrame(
        {
            "portal": "immoscout",
            "listing_id": ["1", "2", "3", "4"],
            "geo_precision": ["address", "address", "plz", "plz"],
            "lat": 52.5,
            "lon": 13.4,
        }
    )
    assert buildings(flats).nunique() == 3


def test_prior_scenarios_stay_probabilities(engine) -> None:  # type: ignore[no-untyped-def]
    _, hilfe = engine
    scenarios = prior_scenarios(dict.fromkeys(hilfe.all_feature_ids(), 0.6), hilfe)
    assert all(0 <= p <= 1 for priors in scenarios.values() for p in priors.values())
    rare = prior_scenarios(dict.fromkeys(hilfe.all_feature_ids(), 0.01), hilfe)
    flaws = rare["every hidden flaw in 10 % of flats"]
    assert flaws["bad_ohne_fenster"] == HIDDEN_FLAW
    assert flaws["kue_einbaukueche"] == 0.01


def test_rerun_reproduces_the_published_probability(engine) -> None:  # type: ignore[no-untyped-def]
    table, hilfe = engine
    query = FlatQuery(
        area_m2=60,
        year_min=1910,
        year_max=1910,
        wohnlagen=frozenset({Wohnlage.MITTEL}),
        regions=frozenset({Region.WEST}),
        features={"kue_geraete": True},
    )
    flats = pd.DataFrame(
        {
            "listing_id": [str(i) for i in range(6)],
            "query_json": query.model_dump_json(),
            "in_scope": True,
            "exempt_new_build": False,
            "rent_cold": [500.0, 600.0, 650.0, 700.0, 800.0, 1200.0],
            "area_m2": 60.0,
        }
    )
    priors = dict.fromkeys(hilfe.all_feature_ids(), 0.2)
    published = add_probabilistic(flats, table, hilfe, priors)["p_over_cap"]
    result = rerun(flats, priors, engine, {"kue_geraete": 0.5}, workers=2)
    assert result["published"].tolist() == published.tolist()
    stricter = result["more than 20 % above the comparative rent"]
    assert (stricter <= result["published"]).all()


def test_duplicate_conflicts_counts_contradictions() -> None:
    listings = pd.DataFrame(
        {
            "portal": "immoscout",
            "listing_id": ["1", "2", "3", "4", "5"],
            "dup_cluster": ["a", "a", "b", "b", "c"],
            "dup_size": [2, 2, 2, 2, 1],
            "category": "regular",
            "floor": [1.0, 3.0, 2.0, 2.0, 0.0],
            "street": ["X-Str.", "X-Str.", None, "Y-Str.", "Z-Str."],
        }
    )
    assert duplicate_conflicts(listings) == {
        "merged_pairs": 2,
        "both_floors_known": 2,
        "different_floor": 1,
        "street_missing": 1,
    }


def test_year_outcomes_sum_to_one() -> None:
    shares = year_outcomes(
        pd.DataFrame({"until 1918": [1.0, 0.0, 0.95, 0.5], "1950-1964": [0.9, 0.1, 0.05, 0.95]})
    )
    assert shares == {
        "always over": 0.25,
        "always compliant": 0.25,
        "verdict flips": 0.25,
        "partly unclear": 0.25,
    }
