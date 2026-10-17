"""Reviewed silver standard: model labels plus documented manual corrections.

``review_corrections.csv`` has one row per corrected (listing, field) with the new value
(``ja`` / ``nein`` / empty) and a short reason. It contains no listing text and is committed,
so every change to the reference labels is traceable.
"""

from __future__ import annotations

import csv
from pathlib import Path

from mietcheck.labels.schema import LABEL_FIELDS

REVIEWED_ANNOTATOR = "reviewed"
CORRECTION_COLUMNS = ["portal", "listing_id", "field", "value", "reason"]


def read_corrections(path: Path) -> list[dict[str, str]]:
    """Corrections in file order (later rows win)."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def append_corrections(path: Path, rows: list[dict[str, str]]) -> None:
    """Append corrections, writing the header for a new file."""
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CORRECTION_COLUMNS)
        if new:
            writer.writeheader()
        writer.writerows(rows)


def apply_corrections(
    labels: dict[tuple[str, str], dict[str, str]], corrections: list[dict[str, str]]
) -> dict[tuple[str, str], dict[str, str]]:
    """Return reviewed labels; corrections for unknown listings or fields are rejected."""
    reviewed = {key: {**row, "annotator": REVIEWED_ANNOTATOR} for key, row in labels.items()}
    for correction in corrections:
        key = (correction["portal"], correction["listing_id"])
        if key not in reviewed or correction["field"] not in LABEL_FIELDS:
            raise ValueError(f"invalid correction {correction}")
        if correction["value"] not in ("ja", "nein", ""):
            raise ValueError(f"invalid value in {correction}")
        reviewed[key][correction["field"]] = correction["value"]
    return reviewed
