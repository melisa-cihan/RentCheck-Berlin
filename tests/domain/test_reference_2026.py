"""Checks of the parsed 2026 table against values printed in the brochure."""

import itertools
from collections import Counter

import pytest

from mietcheck.domain.mietspiegel import MietspiegelTable


def test_189_cells_numbered_consecutively(table: MietspiegelTable) -> None:
    assert sorted(c.row for c in table.cells) == list(range(1, 190))
    assert Counter(c.wohnlage for c in table.cells) == {"einfach": 67, "mittel": 62, "gut": 60}


@pytest.mark.parametrize(
    ("wohnlage", "row", "values"),
    [
        ("einfach", 1, (6.53, 9.58, 13.43)),
        ("einfach", 63, (7.50, 10.38, 15.91)),
        ("einfach", 67, (9.11, 14.11, 19.28)),
        ("mittel", 68, (8.07, 11.05, 14.35)),
        ("mittel", 81, (5.90, 7.30, 9.55)),
        ("gut", 165, (7.03, 7.79, 9.20)),
        ("gut", 189, (10.28, 18.42, 23.49)),
    ],
)
def test_spot_values(
    table: MietspiegelTable, wohnlage: str, row: int, values: tuple[float, float, float]
) -> None:
    cell = table.cell(wohnlage, row)
    assert (cell.lower, cell.mean, cell.upper) == values


def test_spans_are_ordered(table: MietspiegelTable) -> None:
    assert all(c.lower <= c.mean <= c.upper for c in table.cells)


def test_area_classes_cover_each_block_without_gaps(table: MietspiegelTable) -> None:
    blocks: dict[tuple[str, str], list[tuple[float, float | None]]] = {}
    for c in table.cells:
        blocks.setdefault((c.wohnlage, c.period), []).append((c.area_from, c.area_to))
    for classes in blocks.values():
        classes.sort()
        assert classes[0][0] == 0
        assert classes[-1][1] is None
        for (_, end), (start, _) in itertools.pairwise(classes):
            assert end == start
