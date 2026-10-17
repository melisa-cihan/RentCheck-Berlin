from pathlib import Path

from mietcheck.labels.schema import COLUMNS, LABEL_FIELDS, read_labels, write_labels


def test_label_roundtrip(tmp_path: Path) -> None:
    path = tmp_path / "labels_test.csv"
    row = {
        "portal": "immoscout",
        "listing_id": "1",
        "annotator": "test",
        "labelled_at": "t",
        "furnished": "ja",
        "whg_kein_balkon": "nein",
        "year_built": "1910",
    }
    write_labels(path, {("immoscout", "1"): row})
    loaded = read_labels(path)[("immoscout", "1")]
    assert loaded["furnished"] == "ja" and loaded["whg_kein_balkon"] == "nein"
    assert loaded["kue_einbaukueche"] == ""  # missing fields stored as "not mentioned"
    assert list(loaded) == COLUMNS
    assert read_labels(tmp_path / "missing.csv") == {}


def test_label_fields_are_extracted_by_llm() -> None:
    from mietcheck.extraction.llm_schema import extraction_fields
    from mietcheck.reference.loader import load_orientierungshilfe

    reference = Path(__file__).resolve().parents[2] / "data" / "reference"
    hilfe = load_orientierungshilfe(reference / "spanneneinordnung_2026.yaml")
    assert set(LABEL_FIELDS) <= set(extraction_fields(hilfe))


def test_scores_and_kappa() -> None:
    from mietcheck.extraction.base import TextFeatures
    from mietcheck.labels.evaluate import cohens_kappa, scores

    labels = {
        ("p", "1"): {"furnished": "ja", "kue_einbaukueche": "ja"},
        ("p", "2"): {"furnished": "", "kue_einbaukueche": "nein"},
        ("p", "3"): {"furnished": "ja", "kue_einbaukueche": ""},
    }
    outputs = {
        ("p", "1"): TextFeatures(furnished=True, mietspiegel={"kue_einbaukueche": True}),
        ("p", "2"): TextFeatures(furnished=True),
        ("p", "3"): TextFeatures(),
    }
    table = scores(labels, {"fake": lambda portal, lid: outputs[(portal, lid)]})
    furnished = table[table.field == "furnished"].iloc[0]
    assert (furnished.tp, furnished.fp, furnished.fn) == (1, 1, 1)
    assert furnished.precision == 0.5 and furnished.recall == 0.5
    kitchen = table[table.field == "kue_einbaukueche"].iloc[0]
    assert kitchen.precision == 1.0 and kitchen.recall == 1.0

    kappa = cohens_kappa(labels, labels)
    assert (kappa.kappa == 1.0).all()


def test_silver_answers_become_label_rows(tmp_path: Path) -> None:
    import json

    from mietcheck.labels.silver import schema, to_label_rows

    answer = {f: "nicht erwähnt" for f in LABEL_FIELDS} | {
        "furnished": "ja",
        "whg_kein_balkon": "nein",
        "year_built": 1910,
    }
    path = tmp_path / "answers.jsonl"
    path.write_text(json.dumps({"key": "immoscout:7", "answer": json.dumps(answer)}) + "\n")
    row = to_label_rows(path)[("immoscout", "7")]
    assert (row["furnished"], row["whg_kein_balkon"], row["kue_einbaukueche"]) == ("ja", "nein", "")
    assert row["year_built"] == "1910" and row["annotator"] == "qwen72b"
    assert set(schema()["required"]) == {*LABEL_FIELDS, "year_built"}


def test_corrections_are_applied_and_validated(tmp_path: Path) -> None:
    import pytest

    from mietcheck.labels.review import append_corrections, apply_corrections, read_corrections

    labels = {("immoscout", "1"): {"portal": "immoscout", "listing_id": "1", "furnished": "ja"}}
    path = tmp_path / "corrections.csv"
    append_corrections(
        path,
        [
            {
                "portal": "immoscout",
                "listing_id": "1",
                "field": "furnished",
                "value": "",
                "reason": "only fitted kitchen",
            }
        ],
    )
    reviewed = apply_corrections(labels, read_corrections(path))
    assert reviewed[("immoscout", "1")]["furnished"] == ""
    assert reviewed[("immoscout", "1")]["annotator"] == "reviewed"
    assert labels[("immoscout", "1")]["furnished"] == "ja"  # input unchanged
    with pytest.raises(ValueError):
        apply_corrections(
            labels,
            [{"portal": "x", "listing_id": "9", "field": "furnished", "value": "ja", "reason": ""}],
        )
