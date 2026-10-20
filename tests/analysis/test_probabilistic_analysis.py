from pathlib import Path

import pandas as pd
import pytest

from mietcheck.analysis.probabilistic import (
    MAX_PRIOR,
    MIN_PRIOR,
    add_probabilistic,
    estimate_priors,
)
from mietcheck.domain.models import FlatQuery, Region, Wohnlage
from mietcheck.reference.loader import load_orientierungshilfe, load_table

REFERENCE = Path(__file__).resolve().parents[2] / "data" / "reference"


@pytest.fixture(scope="module")
def engine():  # type: ignore[no-untyped-def]
    return (
        load_table(REFERENCE / "mietspiegel_2026.csv"),
        load_orientierungshilfe(REFERENCE / "spanneneinordnung_2026.yaml"),
    )


def _query(**features: bool) -> str:
    return FlatQuery(
        area_m2=60,
        year_min=1910,
        year_max=1910,
        wohnlagen=frozenset({Wohnlage.MITTEL}),
        regions=frozenset({Region.WEST}),
        features=features,
    ).model_dump_json()


def test_priors_are_shares_clipped(engine) -> None:  # type: ignore[no-untyped-def]
    _, hilfe = engine
    frame = pd.DataFrame(
        {
            "extractor": ["llm+regex"] * 4 + ["regex"],
            "query_json": [_query(kue_einbaukueche=True)] * 4 + [_query(bad_kein_hwb=True)],
        }
    )
    priors = estimate_priors(frame, hilfe)
    assert set(priors) == hilfe.all_feature_ids()
    assert priors["kue_einbaukueche"] == MAX_PRIOR  # 4/4 clipped to 0.95
    assert priors["bad_kein_hwb"] == MIN_PRIOR  # regex-only rows do not count


def test_add_probabilistic_classes(engine) -> None:  # type: ignore[no-untyped-def]
    table, hilfe = engine
    base = {"query_json": _query(), "in_scope": True, "exempt_new_build": False, "area_m2": 60.0}
    frame = pd.DataFrame(
        [
            {**base, "listing_id": "high", "rent_cold": 1500.0},
            {**base, "listing_id": "low", "rent_cold": 300.0},
            {**base, "listing_id": "newbuild", "rent_cold": 1500.0, "exempt_new_build": True},
            {**base, "listing_id": "norent", "rent_cold": float("nan")},
        ]
    )
    out = add_probabilistic(frame, table, hilfe, {}, n=200).set_index("listing_id")
    assert out.loc["high", "prob_class"] == "likely_over" and out.loc["high", "p_over_cap"] == 1.0
    assert out.loc["low", "prob_class"] == "likely_compliant"
    assert out.loc[["newbuild", "norent"], "prob_class"].isna().all()
    again = add_probabilistic(frame, table, hilfe, {}, n=200).set_index("listing_id")
    assert again.loc["high", "ovm_p50"] == out.loc["high", "ovm_p50"]  # reproducible seeds
