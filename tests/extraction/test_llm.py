import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from mietcheck.extraction.base import TextFeatures
from mietcheck.extraction.llm_batch_io import export_requests, read_answers
from mietcheck.extraction.llm_extractor import PrecomputedLLMExtractor, merge, to_text_features
from mietcheck.extraction.llm_schema import extraction_fields, extraction_parts, json_schema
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


def test_parts_cover_all_text_features(hilfe) -> None:  # type: ignore[no-untyped-def]
    parts = extraction_parts(hilfe)
    assert list(parts) == ["scope", "bad", "kueche", "wohnung", "gebaeude", "wohnumfeld"]
    fields = extraction_fields(hilfe)
    energy = {
        f.id for g in hilfe.groups.values() for f in (*g.minus, *g.plus) if f.kind == "energy"
    }
    assert (hilfe.all_feature_ids() - energy) <= fields.keys()
    assert not energy & fields.keys()
    assert "Laminat" in fields["whg_hochwertiger_boden"]  # shared definitions are used
    schema = json_schema(parts["scope"], with_year=True)
    assert set(schema["required"]) == {*parts["scope"], "year_built"}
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
    assert features.mietspiegel == {"kue_einbaukueche": True}  # whg_kein_balkon: LLM ignored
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
N_PARTS = 6


def _answer_all_parts(
    directory: Path, listing_id: str, answers: dict[str, dict[str, bool]]
) -> None:
    lines = []
    for request in map(json.loads, (directory / "requests.jsonl").read_text().splitlines()):
        if request["key"].startswith(f"immoscout:{listing_id}#"):
            part = request["key"].split("#")[1]
            lines.append(
                json.dumps(
                    {
                        "key": request["key"],
                        "text_hash": request["text_hash"],
                        "answer": json.dumps(answers.get(part, {})),
                    }
                )
            )
    with (directory / "answers.jsonl").open("a") as fh:
        fh.write("\n".join(lines) + "\n")


def test_export_and_read_roundtrip(tmp_path: Path, hilfe) -> None:  # type: ignore[no-untyped-def]
    listings = [_listing("1", LONG), _listing("2", None), _listing("3", "zu kurz")]
    assert export_requests(listings, hilfe, tmp_path) == N_PARTS  # only described listings
    requests = [json.loads(x) for x in (tmp_path / "requests.jsonl").read_text().splitlines()]
    assert {r["key"] for r in requests} == {f"immoscout:1#{p}" for p in extraction_parts(hilfe)}
    assert all(r["user"].startswith("Anzeige:") and "Stuck" in r["user"] for r in requests)
    assert (tmp_path / "llm_batch.py").exists() and (tmp_path / "schemas.json").exists()

    _answer_all_parts(
        tmp_path, "1", {"wohnung": {"whg_stuck": True}, "scope": {"furnished": False}}
    )
    assert export_requests(listings, hilfe, tmp_path) == 0  # answered for this text
    assert (tmp_path / "requests.jsonl").read_text() == ""

    extractor = PrecomputedLLMExtractor(read_answers(tmp_path), hilfe)
    extractor.select("immoscout", "1")
    features = extractor.extract(None, None)
    assert features.mietspiegel == {"whg_stuck": True} and features.furnished is False
    extractor.select("immoscout", "missing")
    assert extractor.extract(None, None) == TextFeatures()


def test_incomplete_parts_are_not_used(tmp_path: Path, hilfe) -> None:  # type: ignore[no-untyped-def]
    export_requests([_listing("1", LONG), _listing("2", LONG)], hilfe, tmp_path)
    _answer_all_parts(tmp_path, "1", {})
    first = json.loads((tmp_path / "requests.jsonl").read_text().splitlines()[-1])  # listing 2
    (tmp_path / "answers.jsonl").open("a").write(
        json.dumps({"key": first["key"], "text_hash": first["text_hash"], "answer": "{}"}) + "\n"
    )
    assert set(read_answers(tmp_path)) == {("immoscout", "1")}


def test_changed_text_is_requeued(tmp_path: Path, hilfe) -> None:  # type: ignore[no-untyped-def]
    assert export_requests([_listing("1", LONG)], hilfe, tmp_path) == N_PARTS
    _answer_all_parts(tmp_path, "1", {})
    assert export_requests([_listing("1", LONG + " Neu: mit Balkon.")], hilfe, tmp_path) == N_PARTS


def test_export_never_drops_open_requests(tmp_path: Path, hilfe) -> None:  # type: ignore[no-untyped-def]
    assert export_requests([_listing("1", LONG)], hilfe, tmp_path) == N_PARTS
    assert export_requests([], hilfe, tmp_path) == 0  # e.g. an empty database backup
    assert len((tmp_path / "requests.jsonl").read_text().splitlines()) == N_PARTS


def test_requests_of_old_prompt_layout_are_dropped(tmp_path: Path, hilfe) -> None:  # type: ignore[no-untyped-def]
    legacy = {"key": "immoscout:9", "text_hash": "x", "system": "s", "user": "u"}
    (tmp_path / "requests.jsonl").write_text(json.dumps(legacy) + "\n")
    export_requests([_listing("1", LONG)], hilfe, tmp_path)
    keys = [json.loads(x)["key"] for x in (tmp_path / "requests.jsonl").read_text().splitlines()]
    assert "immoscout:9" not in keys and len(keys) == N_PARTS


def test_changed_definition_is_requeued(tmp_path: Path, hilfe) -> None:  # type: ignore[no-untyped-def]
    from mietcheck.extraction import definitions

    assert export_requests([_listing("1", LONG)], hilfe, tmp_path) == N_PARTS
    _answer_all_parts(tmp_path, "1", {})
    assert export_requests([_listing("1", LONG)], hilfe, tmp_path) == 0
    original = definitions.DEFINITIONS["whg_stuck"]
    try:
        definitions.DEFINITIONS["whg_stuck"] = original + " (geändert)"
        assert export_requests([_listing("1", LONG)], hilfe, tmp_path) == 1  # only that part
    finally:
        definitions.DEFINITIONS["whg_stuck"] = original
