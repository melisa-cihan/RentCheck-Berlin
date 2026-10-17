import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from mietcheck.extraction.base import TextFeatures
from mietcheck.extraction.llm_batch_io import export_requests, read_answers
from mietcheck.extraction.llm_extractor import PrecomputedLLMExtractor, merge, to_text_features
from mietcheck.extraction.llm_schema import extraction_fields, json_schema
from mietcheck.processing.normalize import NormalizedListing
from mietcheck.reference.loader import load_orientierungshilfe

REFERENCE = Path(__file__).resolve().parents[2] / "data" / "reference"


@pytest.fixture(scope="module")
def hilfe():  # type: ignore[no-untyped-def]
    return load_orientierungshilfe(REFERENCE / "spanneneinordnung_2026.yaml")


def _listing(listing_id: str, description: str | None) -> NormalizedListing:
    now = datetime(2026, 10, 1, tzinfo=UTC)
    return NormalizedListing(
        portal="immoscout",
        listing_id=listing_id,
        url="u",
        first_seen=now,
        last_seen=now,
        times_seen=1,
        title="Schöne Wohnung",
        description=description,
    )


def test_schema_covers_all_text_features(hilfe) -> None:  # type: ignore[no-untyped-def]
    fields = extraction_fields(hilfe)
    energy = {
        f.id for g in hilfe.groups.values() for f in (*g.minus, *g.plus) if f.kind == "energy"
    }
    assert (hilfe.all_feature_ids() - energy) <= fields.keys()
    assert not energy & fields.keys()
    schema = json_schema(hilfe)
    assert set(schema["required"]) == set(schema["properties"])
    assert schema["additionalProperties"] is False


def test_answer_conversion_ignores_garbage(hilfe) -> None:  # type: ignore[no-untyped-def]
    answer = {
        "furnished": True,
        "temporary": None,
        "kue_einbaukueche": True,
        "whg_kein_balkon": False,
        "year_built": 3020,
        "unknown_key": True,
        "comprehensive_modernisation": True,
    }
    features = to_text_features(answer, hilfe)
    assert features.furnished is True and features.temporary is None
    assert features.year_built is None  # implausible year dropped
    assert features.mietspiegel == {"kue_einbaukueche": True, "whg_kein_balkon": False}
    unsupported = to_text_features({"kue_keine_spuele": False, "bad_kein_hwb": False}, hilfe)
    assert unsupported.mietspiegel == {}  # "false" without explicit evidence -> unknown
    assert features.comprehensive_modernisation is True


def test_merge_prefers_llm_and_keeps_regex_gaps() -> None:
    regex = TextFeatures(furnished=True, year_max=1949, mietspiegel={"whg_stuck": True})
    llm = TextFeatures(furnished=False, mietspiegel={"kue_einbaukueche": True})
    merged = merge(regex, llm)
    assert merged.furnished is False
    assert merged.year_max == 1949
    assert merged.mietspiegel == {"whg_stuck": True, "kue_einbaukueche": True}


LONG = (
    "Altbau mit Stuck und Einbauküche in ruhiger Lage, frisch renoviert, Parkett in allen Räumen."
)


def test_export_and_read_roundtrip(tmp_path: Path, hilfe) -> None:  # type: ignore[no-untyped-def]
    listings = [_listing("1", LONG), _listing("2", None), _listing("3", "zu kurz")]
    assert export_requests(listings, hilfe, tmp_path) == 1  # only listings with a description
    request = json.loads((tmp_path / "requests.jsonl").read_text())
    assert request["key"] == "immoscout:1" and "Stuck" in request["user"]
    assert (tmp_path / "llm_batch.py").exists() and (tmp_path / "schema.json").exists()

    answer = {
        "key": "immoscout:1",
        "text_hash": request["text_hash"],
        "answer": json.dumps({"whg_stuck": True}),
    }
    (tmp_path / "answers.jsonl").write_text(json.dumps(answer) + "\n")
    assert export_requests(listings, hilfe, tmp_path) == 0  # answered for this text
    assert (tmp_path / "requests.jsonl").read_text() == ""

    extractor = PrecomputedLLMExtractor(read_answers(tmp_path), hilfe)
    extractor.select("immoscout", "1")
    assert extractor.extract(None, None).mietspiegel == {"whg_stuck": True}
    extractor.select("immoscout", "missing")
    assert extractor.extract(None, None) == TextFeatures()


def test_changed_text_is_requeued(tmp_path: Path, hilfe) -> None:  # type: ignore[no-untyped-def]
    assert export_requests([_listing("1", LONG)], hilfe, tmp_path) == 1
    request = json.loads((tmp_path / "requests.jsonl").read_text())
    (tmp_path / "answers.jsonl").write_text(
        json.dumps({"key": "immoscout:1", "text_hash": request["text_hash"], "answer": "{}"}) + "\n"
    )
    assert export_requests([_listing("1", LONG + " Neu: mit Balkon.")], hilfe, tmp_path) == 1


def test_export_never_drops_open_requests(tmp_path: Path, hilfe) -> None:  # type: ignore[no-untyped-def]
    assert export_requests([_listing("1", LONG)], hilfe, tmp_path) == 1
    assert export_requests([], hilfe, tmp_path) == 0  # e.g. an empty database backup
    assert len((tmp_path / "requests.jsonl").read_text().splitlines()) == 1
