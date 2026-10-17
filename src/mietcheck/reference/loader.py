"""Load parsed reference data (CSV/YAML in ``data/reference``) into domain objects."""

from __future__ import annotations

import csv
from pathlib import Path

import yaml

from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.models import MietspiegelCell
from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.reference.mietspiegel_pdf import MietspiegelRow

CSV_FIELDS = list(MietspiegelRow.model_fields)


def write_table_csv(rows: list[MietspiegelRow], path: Path) -> None:
    """Write parsed rows to CSV (one line per Mietspiegel cell)."""
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in sorted(rows, key=lambda r: r.row):
            writer.writerow(row.model_dump())


def load_table(path: Path) -> MietspiegelTable:
    """Read a Mietspiegel CSV into a :class:`MietspiegelTable`."""
    with path.open(encoding="utf-8") as fh:
        records = [
            {key: (value if value != "" else None) for key, value in record.items()}
            for record in csv.DictReader(fh)
        ]
    return MietspiegelTable(MietspiegelCell.model_validate(r) for r in records)


def load_orientierungshilfe(path: Path) -> Orientierungshilfe:
    """Read the Spanneneinordnung YAML."""
    return Orientierungshilfe.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def table_path(reference_dir: Path, edition: int) -> Path:
    """Conventional CSV location of an edition."""
    return reference_dir / f"mietspiegel_{edition}.csv"
