"""What drives overpricing? Hedonic model of the rent ratio (asking rent / local comparative rent).

The target already contains everything the Mietspiegel prices in (Wohnlage, construction period,
size class, known features), so the model explains the overshoot *beyond* the Mietspiegel.
District names are deliberately not a feature: cross-validation groups by district (spatial CV),
so location enters only through coordinates, distance to the centre and Ost/West. Contributions
per flat are SHAP values computed by LightGBM itself (``pred_contrib``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupKFold, KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

CENTRE = (52.5219, 13.4132)  # Alexanderplatz
EARTH_RADIUS_KM = 6371.0
RATIO_RANGE = (0.3, 4.0)  # outside: data errors (e.g. rent typed per m² or with a missing digit)
N_SPLITS = 6
SEED = 42
WOHNLAGE_RANK = {"einfach": 0, "mittel": 1, "gut": 2}
BOOL_FEATURES = ["balcony", "fitted_kitchen", "lift", "cellar", "garden"]
NUMERIC_FEATURES = [
    "area_m2",
    "rooms",
    "year_built",
    "floor",
    "energy_kwh",
    "wohnlage_rank",
    "ost",
    "dist_centre_km",
    "lat",
    "lon",
    "n_features_known",
    *BOOL_FEATURES,
]
CATEGORICAL_FEATURES = ["portal", "landlord_type", "condition"]
FEATURE_LABEL = {
    "area_m2": "Wohnfläche (m²)",
    "rooms": "Zimmer",
    "year_built": "Baujahr",
    "floor": "Etage",
    "energy_kwh": "Energiekennwert (kWh/m²a)",
    "wohnlage_rank": "Wohnlage",
    "ost": "Ost (alte Bezirksgrenzen)",
    "dist_centre_km": "Entfernung zum Alexanderplatz (km)",
    "lat": "Breitengrad",
    "lon": "Längengrad",
    "n_features_known": "bekannte Merkmale",
    "balcony": "Balkon",
    "fitted_kitchen": "Einbauküche",
    "lift": "Aufzug",
    "cellar": "Keller",
    "garden": "Garten",
    "portal": "Portal",
    "landlord_type": "Vermietertyp",
    "condition": "Zustand",
}
LGBM_PARAMS: dict[str, Any] = {
    "n_estimators": 400,
    "learning_rate": 0.03,
    "num_leaves": 15,
    "min_child_samples": 20,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_lambda": 1.0,
    "random_state": SEED,
    "verbose": -1,
}


@dataclass(frozen=True)
class ModelData:
    """Feature matrix, target and spatial groups of the regular, assessable flats."""

    X: pd.DataFrame
    y: pd.Series
    groups: pd.Series


def _distance_km(lat: pd.Series, lon: pd.Series) -> pd.Series:
    lat1, lon1 = math.radians(CENTRE[0]), math.radians(CENTRE[1])
    lat2, lon2 = np.radians(lat), np.radians(lon)
    h = (
        np.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    )
    return pd.Series(2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(h)), index=lat.index)


def model_data(flats: pd.DataFrame) -> ModelData:
    """Regular flats with a rent ratio in the plausible range, as model inputs."""
    data = flats[(flats["category"] == "regular") & flats["ratio_p50"].between(*RATIO_RANGE)].copy()
    data["wohnlage_rank"] = data["wohnlage"].map(WOHNLAGE_RANK)
    data["ost"] = data["region"].map({"Ost": 1.0, "West": 0.0})
    data["dist_centre_km"] = _distance_km(data["lat"], data["lon"])
    for column in BOOL_FEATURES:
        data[column] = data[column].map({True: 1.0, False: 0.0})
    features = data[NUMERIC_FEATURES + CATEGORICAL_FEATURES].copy()
    features[NUMERIC_FEATURES] = features[NUMERIC_FEATURES].astype(float)
    for column in CATEGORICAL_FEATURES:
        features[column] = features[column].fillna("unbekannt").astype("category")
    groups = data["bezirk"].fillna("unbekannt")
    return ModelData(
        features.reset_index(drop=True),
        data["ratio_p50"].reset_index(drop=True),
        groups.reset_index(drop=True),
    )


def _linear() -> Any:
    numeric = make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler())
    categorical = OneHotEncoder(handle_unknown="ignore")
    return make_pipeline(
        ColumnTransformer(
            [("num", numeric, NUMERIC_FEATURES), ("cat", categorical, CATEGORICAL_FEATURES)]
        ),
        RidgeCV(alphas=np.logspace(-2, 3, 20)),
    )


def _boosting() -> Any:
    from lightgbm import LGBMRegressor

    return LGBMRegressor(**LGBM_PARAMS)


MODELS = {
    "Mittelwert": lambda: DummyRegressor(),
    "Linear (Ridge)": _linear,
    "Gradient Boosting": _boosting,
}


def cross_validate(data: ModelData) -> pd.DataFrame:
    """R² and MAE per model, with spatial (by district) and random folds for comparison."""
    schemes = {
        "räumlich (Bezirk)": GroupKFold(n_splits=min(N_SPLITS, data.groups.nunique())),
        "zufällig": KFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED),
    }
    rows = []
    for scheme, splitter in schemes.items():
        for name, build in MODELS.items():
            predictions = pd.Series(np.nan, index=data.y.index)
            groups = data.groups if isinstance(splitter, GroupKFold) else None
            for train, test in splitter.split(data.X, data.y, groups):
                model = build().fit(data.X.iloc[train], data.y.iloc[train])
                predictions.iloc[test] = model.predict(data.X.iloc[test])
            rows.append(
                {
                    "cv": scheme,
                    "model": name,
                    "r2": r2_score(data.y, predictions),
                    "mae": mean_absolute_error(data.y, predictions),
                    "n": len(data.y),
                }
            )
    return pd.DataFrame(rows)


def explain(data: ModelData) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit the boosting model on all flats; return (mean |SHAP| per feature, SHAP per flat)."""
    model = _boosting().fit(data.X, data.y)
    contributions = model.predict(data.X, pred_contrib=True)
    shap = pd.DataFrame(contributions[:, :-1], columns=data.X.columns)
    importance = (
        shap.abs()
        .mean()
        .rename("mean_abs_shap")
        .rename_axis("feature")
        .reset_index()
        .assign(label=lambda f: f["feature"].map(FEATURE_LABEL))
        .sort_values("mean_abs_shap", ascending=False, ignore_index=True)
    )
    return importance, shap


DEPENDENCE_BINS = 6


def _interval_labels(intervals: pd.Index) -> list[str]:
    """Shortest distinct labels ("4–6", or "0.5–1.2" for small ranges)."""
    for digits in (0, 1, 2, 3):
        # "+ 0.0" turns a rounded -0.0 (qcut's lower edge just below 0) into 0.0
        labels = [
            f"{round(i.left, digits) + 0.0:.{digits}f}–{round(i.right, digits) + 0.0:.{digits}f}"
            for i in intervals
        ]
        if len(set(labels)) == len(labels):
            return labels
    return [str(i) for i in intervals]


def dependence(data: ModelData, shap: pd.DataFrame, feature: str) -> pd.DataFrame:
    """Mean SHAP value of ``feature`` per value group (quantile bins for numbers).

    Shows the direction of an effect: positive = raises the rent ratio, in ratio points.
    """
    values = data.X[feature]
    if isinstance(values.dtype, pd.CategoricalDtype):
        groups = values.astype(str)
    elif values.nunique() <= 2:
        groups = values.map({1.0: "ja", 0.0: "nein"}).fillna("unbekannt")
    else:
        bins = pd.qcut(values, DEPENDENCE_BINS, duplicates="drop")
        labels = _interval_labels(bins.cat.categories)
        groups = bins.cat.rename_categories(labels).astype(object).fillna("unbekannt").astype(str)
    frame = pd.DataFrame({"group": groups, "shap": shap[feature]})
    result = frame.groupby("group").agg(mean_shap=("shap", "mean"), n=("shap", "size"))
    if isinstance(values.dtype, pd.CategoricalDtype):
        order = result["mean_shap"].sort_values().index  # categories: by effect
    else:
        order = values.groupby(groups).median().sort_values(na_position="last").index
    return result.reindex(order).reset_index()


TOP_DEPENDENCE = 6


def model_report(flats: pd.DataFrame, value_labels: dict[str, dict[str, str]]) -> dict[str, Any]:
    """Cross-validation, SHAP importance and effect curves as one JSON-ready report."""
    data = model_data(flats)
    importance, shap = explain(data)
    effects = []
    for feature in importance["feature"].head(TOP_DEPENDENCE):
        curve = dependence(data, shap, str(feature))
        labels = value_labels.get(str(feature), {})
        effects.append(
            {
                "feature": feature,
                "label": FEATURE_LABEL[str(feature)],
                "groups": [
                    {"group": labels.get(g, g), "mean_shap": float(m), "n": int(n)}
                    for g, m, n in curve.itertuples(index=False)
                ],
            }
        )
    return {
        "n": len(data.y),
        "target": "Angebotsmiete / ortsübliche Vergleichsmiete (Median-Schätzung)",
        "cv": cross_validate(data).to_dict("records"),
        "importance": importance.to_dict("records"),
        "effects": effects,
    }
