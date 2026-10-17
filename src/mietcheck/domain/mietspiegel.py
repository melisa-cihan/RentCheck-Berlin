"""Lookup of Mietspiegel cells for a (possibly uncertain) flat description."""

from __future__ import annotations

from collections.abc import Iterable

from mietcheck.domain.models import FlatQuery, MietspiegelCell, Region

EAST_WEST_SPLIT = (1973, 1990)
# "Wendewohnungen": financed by the GDR, construction started before 3 Oct 1990, finished
# afterwards. They belong to "1973 bis 1990 Ost". Without information we assume they could
# have been completed up to this year (our modelling assumption, see docs/decisions.md).
WENDE_MAX_COMPLETION_YEAR = 1993


class MietspiegelTable:
    """All cells of one Mietspiegel edition."""

    def __init__(self, cells: Iterable[MietspiegelCell]) -> None:
        self.cells = list(cells)
        if not self.cells:
            raise ValueError("empty Mietspiegel table")
        self.edition = self.cells[0].edition
        self.max_year = max(c.period_to or 0 for c in self.cells)

    def cell(self, wohnlage: str, row: int) -> MietspiegelCell:
        """Cell by Wohnlage and printed row number."""
        for cell in self.cells:
            if cell.wohnlage == wohnlage and cell.row == row:
                return cell
        raise KeyError(f"{wohnlage}/{row}")

    def candidates(self, query: FlatQuery) -> list[MietspiegelCell]:
        """All cells the flat could belong to, given the uncertainty in ``query``."""
        return [
            cell
            for cell in self.cells
            if cell.wohnlage in query.wohnlagen
            and cell.matches_area(query.area_m2)
            and _period_possible(cell, query)
        ]


def _overlaps(cell: MietspiegelCell, year_min: int, year_max: int) -> bool:
    start = cell.period_from if cell.period_from is not None else -10_000
    end = cell.period_to if cell.period_to is not None else 10_000
    return start <= year_max and year_min <= end


def _period_possible(cell: MietspiegelCell, query: FlatQuery) -> bool:
    """Whether a flat built in [year_min, year_max] can fall into the cell's period."""
    if cell.region is Region.OST:
        if Region.OST not in query.regions:
            return False
        # Ost period covers 1973-1990 plus Wendewohnungen completed later.
        if _overlaps(cell, query.year_min, query.year_max):
            return True
        could_be_wende = query.wendewohnung is not False and (
            query.year_min <= WENDE_MAX_COMPLETION_YEAR and query.year_max > EAST_WEST_SPLIT[1]
        )
        return could_be_wende
    if cell.region is Region.WEST:
        return Region.WEST in query.regions and _overlaps(cell, query.year_min, query.year_max)
    if cell.period_from == EAST_WEST_SPLIT[1] + 1 and query.wendewohnung is True:
        return False  # "1991 bis 2001 ohne Wendewohnungen"
    return _overlaps(cell, query.year_min, query.year_max)
