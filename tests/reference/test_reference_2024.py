"""The parsed Mietspiegel 2024 against values printed in the official table (table.pdf)."""

from pathlib import Path

import pytest

from mietcheck.reference.loader import load_table

TABLE = load_table(
    Path(__file__).resolve().parents[2] / "data" / "reference" / "mietspiegel_2024.csv"
)


def test_cell_count_and_rows() -> None:
    assert len(TABLE.cells) == 163
    assert sorted(c.row for c in TABLE.cells) == list(range(1, 164))


@pytest.mark.parametrize(
    ("row", "values"),
    [
        (1, (7.19, 9.87, 14.19)),  # einfach, bis 1918, bis unter 35 m²
        (46, (7.24, 9.98, 14.48)),  # einfach, 2010 bis 2015, alle Wohnflächen
        (50, (7.68, 10.12, 12.76)),  # mittel, bis 1918, bis unter 35 m²
    ],
)
def test_printed_values(row: int, values: tuple[float, float, float]) -> None:
    cell = next(c for c in TABLE.cells if c.row == row)
    assert (cell.lower, cell.mean, cell.upper) == values
