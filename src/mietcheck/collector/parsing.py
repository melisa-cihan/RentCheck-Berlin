"""Helpers for reading German-formatted numbers and texts from portal pages."""

from __future__ import annotations

import hashlib
import re

_NUMBER = re.compile(r"-?\d{1,3}(?:\.\d{3})+(?:,\d+)?|-?\d+(?:,\d+)?")
_WHITESPACE = re.compile(r"\s+")


def parse_german_number(text: str | None) -> float | None:
    """Parse the first German-formatted number in ``text`` ("1.349,50 €" -> 1349.5)."""
    if not text:
        return None
    match = _NUMBER.search(text.replace("\xa0", " "))
    if not match:
        return None
    return float(match.group().replace(".", "").replace(",", "."))


def clean_text(text: str | None) -> str:
    """Collapse whitespace and strip."""
    return _WHITESPACE.sub(" ", text or "").strip()


def pseudonymise(value: str | None, salt: str = "mietcheck") -> str | None:
    """Stable, non-reversible identifier for grouping (e.g. same landlord) without storing it."""
    if not value:
        return None
    return hashlib.sha256(f"{salt}:{value}".encode()).hexdigest()[:16]
