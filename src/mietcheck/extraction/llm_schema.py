"""Prompt and JSON schema for LLM feature extraction, generated from the Orientierungshilfe.

Every feature is tri-state: true (explicitly present), false (explicitly absent),
null (not mentioned). The schema is enforced by guided decoding in vLLM.
"""

from __future__ import annotations

from typing import Any

from mietcheck.domain.orientierungshilfe import Orientierungshilfe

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


def extraction_fields(hilfe: Orientierungshilfe) -> dict[str, str]:
    """All boolean fields (scope flags + Orientierungshilfe features) with descriptions.

    Energy-value items are excluded: they are derived from the kWh value, not from text.
    """
    fields = dict(SCOPE_FIELDS)
    for group in hilfe.groups.values():
        for sign, features in (("wohnwertmindernd", group.minus), ("wohnwerterhöhend", group.plus)):
            for feature in features:
                if feature.kind != "energy":
                    fields[feature.id] = f"[{group.name}, {sign}] {feature.text}"
    return fields


def json_schema(hilfe: Orientierungshilfe) -> dict[str, Any]:
    """JSON schema for guided decoding."""
    properties: dict[str, Any] = {
        key: {"anyOf": [{"type": "boolean"}, {"type": "null"}], "description": text}
        for key, text in extraction_fields(hilfe).items()
    }
    properties["year_built"] = {"anyOf": [{"type": "integer"}, {"type": "null"}]}
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def user_prompt(title: str | None, description: str | None, hilfe: Orientierungshilfe) -> str:
    """Prompt with the field list and the (truncated) listing text."""
    fields = "\n".join(f"- {key}: {text}" for key, text in extraction_fields(hilfe).items())
    text = f"{title or ''}\n\n{description or ''}"[:MAX_TEXT_CHARS]
    return f'Felder:\n{fields}\n- year_built: Baujahr (Zahl)\n\nAnzeige:\n"""\n{text}\n"""'
