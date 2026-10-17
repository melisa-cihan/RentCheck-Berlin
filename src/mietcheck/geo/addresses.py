"""Parsing and normalisation of German address strings (pure functions)."""

from __future__ import annotations

import re

from pydantic import BaseModel

_PLZ = re.compile(r"\b(1[0-4]\d{3})\b")
_STREET_NUMBER = re.compile(
    r"^(?P<street>[^\d,]*?[A-Za-zÄÖÜäöüß.)])\s*(?P<number>\d{1,4}\s?[a-zA-Z]?\b)?(?:\s*[-/–]\s*\d+\s?[a-zA-Z]?)?\s*$"
)
_UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
_STRASSE = re.compile(r"(str\.?|strasse)$")
_NOT_A_STREET = re.compile(r"^(berlin|ot|ortsteil|nähe|naehe|xx+)$", re.IGNORECASE)
_HIDDEN_NUMBER = re.compile(r"\s+(x{1,4}|\.{2,}|\*+)\s*$", re.IGNORECASE)  # "Holzmannstr. xx"


class ParsedAddress(BaseModel):
    """Address parts found in a listing."""

    street: str | None = None
    number: str | None = None
    plz: str | None = None
    locality: str | None = None


def normalize_street(street: str) -> str:
    """Canonical street key: lower case, umlauts transliterated, "Str."/"Straße" unified."""
    key = street.lower().translate(_UMLAUTS)
    key = re.sub(r"[^a-z0-9]", "", key)
    return _STRASSE.sub("strasse", key)


def normalize_number(number: str) -> str:
    """Canonical house number as in the Wohnlage data: zero-padded digits + upper-case letter."""
    match = re.match(r"\s*(\d+)\s*([a-zA-Z]?)", number)
    if not match:
        return number.strip().upper()
    return f"{int(match.group(1)):03d}{match.group(2).upper()}"


def parse_address(text: str | None) -> ParsedAddress:
    """Split strings like ``"Lindenstraße 28d, 12555 Berlin, Köpenick"`` into parts.

    Portals write addresses in many forms; anything unrecognised is left ``None``.
    """
    if not text:
        return ParsedAddress()
    plz = _PLZ.search(text)
    parts = [p.strip() for p in text.split(",") if p.strip()]
    street = number = None
    if parts:
        first = _HIDDEN_NUMBER.sub("", _PLZ.sub("", parts[0]).strip())
        match = _STREET_NUMBER.match(first)
        candidate = match.group("street").strip() if match else None
        if candidate and not _NOT_A_STREET.match(candidate) and not candidate.endswith(")"):
            street = candidate
            number = match.group("number") if match and match.group("number") else None
    locality = parts[-1] if len(parts) > 1 else None
    return ParsedAddress(
        street=street,
        number=number.strip() if number else None,
        plz=plz.group(1) if plz else None,
        locality=locality,
    )


_LOCALITY_SPLIT = re.compile(r"[,()]|\s+-\s+|\s+–\s+")


def locality_candidates(text: str | None) -> list[str]:
    """Possible Ortsteil names in an address string, most specific first.

    ``"Schöneberg (Schöneberg), Berlin"`` -> ``["Schöneberg"]``;
    ``"10557 Berlin - Mitte"`` -> ``["Mitte"]``.
    """
    if not text:
        return []
    pieces = [_PLZ.sub("", p).strip() for p in _LOCALITY_SPLIT.split(text)]
    names = [p for p in pieces if p and p.lower() != "berlin" and not any(c.isdigit() for c in p)]
    seen: list[str] = []
    for name in reversed(names):
        if name not in seen:
            seen.append(name)
    return seen


def normalize_place(name: str) -> str:
    """Canonical key for Ortsteil names."""
    return re.sub(r"[^a-z]", "", name.lower().translate(_UMLAUTS))
