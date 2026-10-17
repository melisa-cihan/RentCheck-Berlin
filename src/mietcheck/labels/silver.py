"""Silver-standard labels from a larger model (different model and prompt than the extractor).

The extractor under evaluation is Qwen2.5-14B (six prompt parts, 86 fields). The labeller is
Qwen2.5-72B with one prompt covering only the evaluated fields and three-way answers, so their
errors are less correlated. Both use the shared definitions of ``extraction.definitions``.
Disagreements are reviewed afterwards; a human spot-check estimates label quality.
"""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from mietcheck.extraction.llm_batch_io import BATCH_SCRIPT, text_hash
from mietcheck.extraction.llm_schema import MAX_TEXT_CHARS
from mietcheck.labels.schema import LABEL_FIELDS, YEAR_FIELD

ANNOTATOR = "qwen72b"
SYSTEM_PROMPT = """Du annotierst Berliner Wohnungsanzeigen für eine wissenschaftliche Auswertung.
Beantworte jede Frage ausschließlich anhand des Anzeigentextes:
- "ja": der Text nennt das Merkmal ausdrücklich.
- "nein": der Text schließt es ausdrücklich aus (z. B. "ohne Balkon", "unmöbliert").
- "nicht erwähnt": alles andere. Im Zweifel "nicht erwähnt". Nicht raten.
Baujahr nur als Zahl, wenn es im Text steht, sonst null."""
ANSWERS = ["ja", "nein", "nicht erwähnt"]


def schema() -> dict[str, Any]:
    """JSON schema: one enum per label field plus the construction year."""
    properties: dict[str, Any] = {f: {"enum": ANSWERS} for f in LABEL_FIELDS}
    properties[YEAR_FIELD] = {"anyOf": [{"type": "integer"}, {"type": "null"}]}
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def user_prompt(title: str, description: str) -> str:
    """Questions plus listing text."""
    questions = "\n".join(f"- {field}: {question}" for field, question in LABEL_FIELDS.items())
    text = f"{title}\n\n{description}"[:MAX_TEXT_CHARS]
    return f'Fragen:\n{questions}\n- {YEAR_FIELD}: Baujahr\n\nAnzeige:\n"""\n{text}\n"""'


def export(sample: pd.DataFrame, directory: Path) -> int:
    """Write labelling requests for every sampled listing."""
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "requests.jsonl").open("w", encoding="utf-8") as fh:
        for row in sample.itertuples():
            request = {
                "key": f"{row.portal}:{row.listing_id}",
                "text_hash": text_hash(str(row.title), str(row.description)),
                "system": SYSTEM_PROMPT,
                "user": user_prompt(str(row.title), str(row.description)),
            }
            fh.write(json.dumps(request, ensure_ascii=False) + "\n")
    (directory / "schema.json").write_text(json.dumps(schema()), encoding="utf-8")
    shutil.copy(BATCH_SCRIPT, directory / "llm_batch.py")
    return len(sample)


def to_label_rows(answers_path: Path) -> dict[tuple[str, str], dict[str, str]]:
    """Convert model answers to the label-file format of the labelling tool."""
    mapping = {"ja": "ja", "nein": "nein", "nicht erwähnt": ""}
    rows: dict[tuple[str, str], dict[str, str]] = {}
    with answers_path.open(encoding="utf-8") as fh:
        for record in map(json.loads, fh):
            answer = json.loads(record["answer"])
            portal, listing_id = record["key"].split(":", 1)
            year = answer.get(YEAR_FIELD)
            rows[(portal, listing_id)] = {
                "portal": portal,
                "listing_id": listing_id,
                "annotator": ANNOTATOR,
                "labelled_at": datetime.now(UTC).isoformat(timespec="seconds"),
                **{f: mapping.get(answer.get(f, ""), "") for f in LABEL_FIELDS},
                YEAR_FIELD: str(year) if isinstance(year, int) else "",
            }
    return rows
