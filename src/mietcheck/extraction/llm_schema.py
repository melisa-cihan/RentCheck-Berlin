"""Prompt and JSON schema for LLM feature extraction, generated from the Orientierungshilfe.

Every feature is tri-state: true (explicitly present), false (explicitly absent),
null (not mentioned). The schema is enforced by guided decoding in vLLM.
"""

from __future__ import annotations

from typing import Any

from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.extraction.definitions import DEFINITIONS

MAX_TEXT_CHARS = 6000
SCOPE_FIELDS: dict[str, str] = {
    "furnished": "Wohnung wird möbliert oder teilmöbliert vermietet",
    "temporary": "Befristeter Mietvertrag, Zwischenmiete oder Wohnen auf Zeit",
    "swap": "Wohnungstausch-Angebot (keine normale Vermietung)",
    "wg_room": "Es wird nur ein Zimmer in einer WG vermietet",
    "wbs_required": "Wohnberechtigungsschein (WBS) erforderlich",
    "senior_housing": "Seniorenwohnung oder betreutes Wohnen",
    "first_occupancy": "Erstbezug (Neubau oder nach Sanierung)",
    "comprehensive_modernisation": "Umfassend modernisiert/kernsaniert (wie Neubau), "
    "nicht nur einzelne Renovierungen",
}
SYSTEM_PROMPT = """Du bist Expertin für den Berliner Mietspiegel 2026.
Du liest eine Wohnungsanzeige und füllst ein JSON-Formular aus.
Regeln:
- true nur, wenn die Anzeige das Merkmal ausdrücklich nennt oder eindeutig beschreibt.
- false nur, wenn die Anzeige ausdrücklich sagt, dass es fehlt (z. B. "ohne Balkon").
- null, wenn die Anzeige dazu nichts sagt. Im Zweifel null. Nichts raten oder ableiten.
- year_built: Baujahr als Zahl, nur wenn genannt, sonst null.
Antworte nur mit dem JSON-Objekt."""


SCOPE_PART = "scope"


def extraction_parts(hilfe: Orientierungshilfe) -> dict[str, dict[str, str]]:
    """Fields per prompt part: scope flags, then one part per Merkmalgruppe.

    Shorter prompts keep recall up (one 86-field prompt missed explicit mentions). Field
    descriptions come from :mod:`mietcheck.extraction.definitions` where available. Energy
    items are excluded: they are derived from the kWh value, not from text.
    """
    parts = {SCOPE_PART: {k: DEFINITIONS.get(k, v) for k, v in SCOPE_FIELDS.items()}}
    for group_id, group in hilfe.groups.items():
        fields: dict[str, str] = {}
        for sign, features in (("wohnwertmindernd", group.minus), ("wohnwerterhöhend", group.plus)):
            for feature in features:
                if feature.kind != "energy":
                    fields[feature.id] = f"({sign}) {DEFINITIONS.get(feature.id, feature.text)}"
        parts[group_id] = fields
    return parts


def extraction_fields(hilfe: Orientierungshilfe) -> dict[str, str]:
    """All extracted boolean fields with descriptions (all parts combined)."""
    return {k: v for part in extraction_parts(hilfe).values() for k, v in part.items()}


def json_schema(fields: dict[str, str], with_year: bool) -> dict[str, Any]:
    """JSON schema for guided decoding of one prompt part."""
    properties: dict[str, Any] = {
        key: {"anyOf": [{"type": "boolean"}, {"type": "null"}]} for key in fields
    }
    if with_year:
        properties["year_built"] = {"anyOf": [{"type": "integer"}, {"type": "null"}]}
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def user_prompt(
    title: str | None, description: str | None, fields: dict[str, str], with_year: bool
) -> str:
    """Prompt with the listing text first (shared prefix for caching), then the questions."""
    listing = f"{title or ''}\n\n{description or ''}"[:MAX_TEXT_CHARS]
    questions = "\n".join(f"- {key}: {text}" for key, text in fields.items())
    year = "\n- year_built: Baujahr (Zahl)" if with_year else ""
    return f'Anzeige:\n"""\n{listing}\n"""\n\nFelder:\n{questions}{year}'
