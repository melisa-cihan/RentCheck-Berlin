"""Parse the Mietspiegel table from the official Berlin brochure PDF.

Each table line looks like::

    13 1919 bis 1949 bis unter 40 m² 7,25 € 8,58 € 10,43 €
    14 40 m² bis unter 50 m² 6,57 € 7,82 € 10,01 €

The construction period (Bezugsfertigkeit) is only printed on the first line of a block and
carries over; the Wohnlage comes from the page heading ("\u2013 einfache Wohnlage").
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

import pdfplumber
from pydantic import BaseModel

# 2026 prints "einfache Wohnlage", 2024 "Einfache Wohnlage".
WOHNLAGE_HEADING = re.compile(
    r"Mietspiegeltabelle \d{4} \u2013 (einfache|mittlere|gute) Wohnlage", re.IGNORECASE
)
WOHNLAGE_KEYS = {"einfache": "einfach", "mittlere": "mittel", "gute": "gut"}
EURO = r"(\d+,\d{2}) €"
VALUE = rf"(?:{EURO}|[-*\u2013])"  # a missing value is printed as a dash or star
ROW = re.compile(rf"^(?P<row>\d+) (?P<rest>.*?) {VALUE} {VALUE} {VALUE}$")
AREA = re.compile(
    r"(?:(?P<from>\d+) m² )?bis unter (?P<to>\d+) m²$|ab (?P<ab>\d+) m²$|(?P<all>alle Wohnflächen)$"
)
# Footnote markers (*, **) follow the period or region and are kept in ``footnote``.
PERIOD = re.compile(
    r"^(?P<period>(?:[Bb]is|ab) \d{4}|\d{4} bis \d{4})(?P<region> (?:Ost|West))?(?P<note>\**)\s"
)


class MietspiegelRow(BaseModel):
    """One cell row of the Mietspiegel table."""

    edition: int
    wohnlage: str
    row: int
    period: str
    period_from: int | None
    period_to: int | None
    region: str | None
    footnote: str | None
    area_from: float
    area_to: float | None
    lower: float | None
    mean: float | None
    upper: float | None


def _euro(value: str | None) -> float | None:
    return float(value.replace(",", ".")) if value else None


def _period_bounds(period: str) -> tuple[int | None, int | None]:
    years = [int(y) for y in re.findall(r"\d{4}", period)]
    if period.startswith("bis"):
        return None, years[0]
    if period.startswith("ab"):
        return years[0], None
    return years[0], years[1]


def parse_lines(lines: Iterable[str], edition: int) -> list[MietspiegelRow]:
    """Parse table rows from extracted text lines (pure function, testable without PDFs)."""
    rows: list[MietspiegelRow] = []
    wohnlage: str | None = None
    period: str | None = None
    region: str | None = None
    footnote: str | None = None
    for raw in lines:
        line = " ".join(raw.split())
        heading = WOHNLAGE_HEADING.search(line)
        if heading:
            wohnlage = WOHNLAGE_KEYS[heading.group(1).lower()]
            continue
        match = ROW.match(line)
        if not match or wohnlage is None:
            continue
        rest = match.group("rest")
        period_match = PERIOD.match(rest + " ")
        if period_match:
            period = period_match.group("period").lower()
            region = (period_match.group("region") or "").strip() or None
            footnote = period_match.group("note") or None
            rest = rest[period_match.end() :].strip()
        area = AREA.search(rest)
        if period is None or area is None:
            continue
        lower, mean, upper = (_euro(v) for v in match.groups()[2:5])
        period_from, period_to = _period_bounds(period)
        rows.append(
            MietspiegelRow(
                edition=edition,
                wohnlage=wohnlage,
                row=int(match.group("row")),
                period=period + (f" {region}" if region else ""),
                period_from=period_from,
                period_to=period_to,
                region=region,
                footnote=footnote,
                area_from=float(area.group("ab") or area.group("from") or 0),
                area_to=float(area.group("to")) if area.group("to") else None,
                lower=lower,
                mean=mean,
                upper=upper,
            )
        )
    return rows


def parse_pdf(path: Path, edition: int) -> list[MietspiegelRow]:
    """Extract all table rows from a Mietspiegel brochure or table PDF."""
    with pdfplumber.open(path) as pdf:
        lines = [line for page in pdf.pages for line in (page.extract_text() or "").splitlines()]
    return parse_lines(lines, edition)
