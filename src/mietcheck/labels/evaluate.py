"""Compare extractors with hand labels.

For every field the positive class is "explicitly present" (label *ja*). A prediction counts
as positive when the extractor returns True. "nein" and "nicht erwähnt" are both negative
here; explicit negatives are evaluated separately for fields where they matter
(``whg_kein_balkon``).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

import pandas as pd

from mietcheck.extraction.base import TextFeatures
from mietcheck.labels.schema import LABEL_FIELDS, VALUES

Predictor = Callable[[str, str], TextFeatures]  # (portal, listing_id) -> features


def predicted(features: TextFeatures, field: str) -> bool | None:
    """Value of ``field`` in extractor output (scope flags or Orientierungshilfe ids)."""
    if field in TextFeatures.model_fields:
        value = getattr(features, field)
        return value if isinstance(value, bool) else None
    return features.mietspiegel.get(field)


def scores(
    labels: Mapping[tuple[str, str], Mapping[str, str]], predictors: Mapping[str, Predictor]
) -> pd.DataFrame:
    """Precision, recall and F1 per field and extractor."""
    rows = []
    for name, predict in predictors.items():
        outputs = {key: predict(*key) for key in labels}
        for field in LABEL_FIELDS:
            tp = fp = fn = 0
            for key, label in labels.items():
                truth = VALUES.get(label.get(field, ""), None) is True
                guess = predicted(outputs[key], field) is True
                tp += truth and guess
                fp += guess and not truth
                fn += truth and not guess
            precision = tp / (tp + fp) if tp + fp else None
            recall = tp / (tp + fn) if tp + fn else None
            f1 = (
                2 * precision * recall / (precision + recall)
                if precision and recall
                else (0.0 if precision == 0 or recall == 0 else None)
            )
            rows.append(
                {
                    "extractor": name,
                    "field": field,
                    "support": tp + fn,
                    "tp": tp,
                    "fp": fp,
                    "fn": fn,
                    "precision": precision,
                    "recall": recall,
                    "f1": f1,
                }
            )
    return pd.DataFrame(rows)


def cohens_kappa(
    first: Mapping[tuple[str, str], Mapping[str, str]],
    second: Mapping[tuple[str, str], Mapping[str, str]],
) -> pd.DataFrame:
    """Agreement of two annotators per field over the three classes ja / nein / leer."""
    common = sorted(first.keys() & second.keys())
    rows = []
    for field in LABEL_FIELDS:
        a = [first[k].get(field, "") for k in common]
        b = [second[k].get(field, "") for k in common]
        n = len(common)
        if not n:
            continue
        observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
        classes = set(a) | set(b)
        expected = sum((a.count(c) / n) * (b.count(c) / n) for c in classes)
        kappa = (observed - expected) / (1 - expected) if expected < 1 else 1.0
        rows.append({"field": field, "n": n, "agreement": observed, "kappa": kappa})
    return pd.DataFrame(rows)


def disagreements(
    labels: Mapping[tuple[str, str], Mapping[str, str]],
    predictors: Mapping[str, Predictor],
    texts: Mapping[tuple[str, str], tuple[str, str]],
) -> pd.DataFrame:
    """One row per (listing, field) where any extractor differs from the label."""
    rows = []
    outputs = {name: {k: p(*k) for k in labels} for name, p in predictors.items()}
    for key, label in labels.items():
        for field in LABEL_FIELDS:
            truth = VALUES.get(label.get(field, ""), None)
            guesses = {name: predicted(outputs[name][key], field) for name in predictors}
            if any((g is True) != (truth is True) for g in guesses.values()):
                title, description = texts.get(key, ("", ""))
                rows.append(
                    {
                        "portal": key[0],
                        "listing_id": key[1],
                        "field": field,
                        "label": label.get(field, ""),
                        **guesses,
                        "title": title,
                        "description": description[:1500],
                    }
                )
    return pd.DataFrame(rows)
