"""The English texts cover everything the API sends."""

from mietcheck.analysis import model, views
from mietcheck.api.app import store
from mietcheck.api.english import FEATURE_TEXT, TEXT, english

# Identical in both languages.
SAME = {"ImmoScout24", "Kleinanzeigen", "Immowelt", "Portal", "Median", "P10", "P90"}
SAME_MODELS = {"Linear (Ridge)", "Gradient Boosting"}


def test_view_labels_are_translated() -> None:
    labels = {c.label for c in views.all_columns()} | set(views.COLUMN_GROUPS)
    labels |= set(views.STATUS_SHORT.values()) | set(views.EXCLUSION_LABEL.values())
    labels |= {v for mapping in views.VALUE_LABELS.values() for v in mapping.values()}
    assert labels - SAME - set(TEXT) == set()


def test_model_labels_are_translated() -> None:
    labels = set(model.FEATURE_LABEL.values()) | set(model.MODELS)
    assert labels - SAME - SAME_MODELS - set(TEXT) == set()


def test_features_are_translated() -> None:
    _, hilfe = store.engine()
    ids = {f.id for g in hilfe.groups.values() for f in (*g.minus, *g.plus)}
    assert ids == set(FEATURE_TEXT)
    assert {g.name for g in hilfe.groups.values()} <= set(TEXT)


def test_english_translates_nested_values_and_keys() -> None:
    assert english({"Miete": [{"label": "Keller", "n": 1}]}) == {
        "Rent": [{"label": "Cellar", "n": 1}]
    }
    assert english("Holzmannstraße") == "Holzmannstraße"
