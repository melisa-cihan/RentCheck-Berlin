import numpy as np
import pandas as pd
import pytest

pytest.importorskip("lightgbm")

from mietcheck.analysis.model import (
    RATIO_RANGE,
    cross_validate,
    dependence,
    explain,
    model_data,
    model_report,
)

BEZIRKE = ["Mitte", "Pankow", "Neukölln", "Spandau", "Lichtenberg", "Steglitz-Zehlendorf"]


@pytest.fixture(scope="module")
def flats() -> pd.DataFrame:
    """Synthetic flats: the ratio rises towards the centre and with first occupancy."""
    rng = np.random.default_rng(0)
    n = 600
    lat = 52.52 + rng.uniform(-0.1, 0.1, n)
    lon = 13.41 + rng.uniform(-0.15, 0.15, n)
    first_use = rng.random(n) < 0.3
    distance = np.hypot((lat - 52.52) * 111, (lon - 13.41) * 68)
    ratio = 1.8 - 0.05 * distance + 0.4 * first_use + rng.normal(0, 0.05, n)
    return pd.DataFrame(
        {
            "category": "regular",
            "ratio_p50": ratio,
            "lat": lat,
            "lon": lon,
            "bezirk": rng.choice(BEZIRKE, n),
            "condition": np.where(first_use, "first_time_use", "well_kept"),
            "wohnlage": rng.choice(["einfach", "mittel", "gut"], n),
            "region": rng.choice(["Ost", "West"], n),
            "area_m2": rng.uniform(30, 120, n),
            "rooms": rng.integers(1, 5, n).astype(float),
            "year_built": rng.integers(1900, 2014, n).astype(float),
            "floor": rng.integers(0, 6, n).astype(float),
            "energy_kwh": rng.uniform(50, 200, n),
            "n_features_known": rng.integers(0, 10, n),
            "balcony": rng.random(n) < 0.5,
            "fitted_kitchen": rng.random(n) < 0.5,
            "lift": rng.random(n) < 0.5,
            "cellar": rng.random(n) < 0.5,
            "garden": rng.random(n) < 0.5,
            "portal": rng.choice(["immoscout", "kleinanzeigen"], n),
            "landlord_type": rng.choice(["private", "commercial"], n),
        }
    )


def test_model_data_keeps_plausible_regular_flats(flats: pd.DataFrame) -> None:
    extra = flats.head(3).assign(
        ratio_p50=[0.05, 9.0, 1.2], category=["regular", "regular", "furnished"]
    )
    data = model_data(pd.concat([flats, extra], ignore_index=True))
    assert len(data.y) == len(flats)
    assert data.y.between(*RATIO_RANGE).all()
    assert "bezirk" not in data.X  # district only defines the CV groups
    assert set(data.groups) == set(BEZIRKE)


def test_models_learn_the_signal_in_spatial_cv(flats: pd.DataFrame) -> None:
    cv = cross_validate(model_data(flats)).set_index(["cv", "model"])["r2"]
    spatial = cv.loc["räumlich (Bezirk)"]
    assert spatial["Gradient Boosting"] > 0.8 and spatial["Linear (Ridge)"] > 0.8
    assert abs(spatial["Mittelwert"]) < 0.05
    assert set(cv.index.get_level_values("cv")) == {"räumlich (Bezirk)", "zufällig"}


def test_shap_finds_the_signal_and_its_direction(flats: pd.DataFrame) -> None:
    data = model_data(flats)
    importance, shap = explain(data)
    assert set(importance["feature"].head(2)) == {"condition", "dist_centre_km"}
    effect = dependence(data, shap, "condition").set_index("group")["mean_shap"]
    assert effect["first_time_use"] > 0 > effect["well_kept"]
    distance = dependence(data, shap, "dist_centre_km")["mean_shap"]
    assert distance.iloc[0] > distance.iloc[-1]  # closer to the centre -> higher ratio


def test_report_is_json_ready(flats: pd.DataFrame) -> None:
    import json

    report = model_report(flats, {"condition": {"first_time_use": "Erstbezug"}})
    text = json.dumps(report, ensure_ascii=False)
    assert "Erstbezug" in text and report["n"] == len(flats)
    assert len(report["effects"]) == 6 and len(report["cv"]) == 6
