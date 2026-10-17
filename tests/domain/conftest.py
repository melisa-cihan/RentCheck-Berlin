from pathlib import Path

import pytest

from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.reference.loader import load_orientierungshilfe, load_table

REFERENCE = Path(__file__).resolve().parents[2] / "data" / "reference"


@pytest.fixture(scope="session")
def table() -> MietspiegelTable:
    return load_table(REFERENCE / "mietspiegel_2026.csv")


@pytest.fixture(scope="session")
def hilfe() -> Orientierungshilfe:
    return load_orientierungshilfe(REFERENCE / "spanneneinordnung_2026.yaml")
