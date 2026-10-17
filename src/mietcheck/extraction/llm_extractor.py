"""LLM extractor: results of the GPU batch job, or live calls to an OpenAI-compatible server."""

from __future__ import annotations

import json
from typing import Any

from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.extraction.base import FeatureExtractor, TextFeatures
from mietcheck.extraction.llm_schema import SCOPE_FIELDS

ALTBAU_MAX_YEAR = 1949
# Fields where the 14B extractor is not used. whg_kein_balkon: the model answers true when a
# listing does not mention a balcony at all (precision 0.05 in the evaluation); structured
# portal fields and the regex rule ("ohne Balkon") are used instead.
LLM_IGNORED_FIELDS = frozenset({"whg_kein_balkon"})
# The 14B model often answers "false" for features a listing never mentions ("kitchen has a
# sink"), which would narrow the OVM interval without evidence. "false" is only accepted where
# listings really state the absence; everywhere else it is treated as unknown.
EXPLICIT_FALSE_OK = frozenset(
    {
        "furnished",
        "temporary",
        "swap",
        "wg_room",
        "wbs_required",
        "whg_kein_balkon",
        "kue_einbaukueche",
        "geb_ohne_aufzug_ab_5og",
        "geb_kein_keller",
    }
)


def to_text_features(answer: dict[str, Any], hilfe: Orientierungshilfe) -> TextFeatures:
    """Convert the LLM's JSON answer to :class:`TextFeatures` (unknown keys are ignored)."""
    feature_ids = hilfe.all_feature_ids()
    answer = {
        k: (None if v is False and k not in EXPLICIT_FALSE_OK else v)
        for k, v in answer.items()
        if k not in LLM_IGNORED_FIELDS
    }
    scope = {k: answer.get(k) for k in SCOPE_FIELDS if k != "comprehensive_modernisation"}
    year = answer.get("year_built")
    plausible_year = year if isinstance(year, int) and 1700 <= year <= 2030 else None
    return TextFeatures(
        **{k: v for k, v in scope.items() if isinstance(v, bool)},
        comprehensive_modernisation=answer.get("comprehensive_modernisation"),
        year_built=plausible_year,
        mietspiegel={k: v for k, v in answer.items() if k in feature_ids and isinstance(v, bool)},
    )


class PrecomputedLLMExtractor(FeatureExtractor):
    """Serves answers produced by the GPU batch job, keyed by (portal, listing_id)."""

    name = "llm"

    def __init__(self, answers: dict[tuple[str, str], str], hilfe: Orientierungshilfe) -> None:
        self._answers = answers
        self._hilfe = hilfe
        self._current: tuple[str, str] | None = None

    def select(self, portal: str, listing_id: str) -> None:
        """Choose the listing whose answer the next :meth:`extract` call returns."""
        self._current = (portal, listing_id)

    def has_answer(self, portal: str, listing_id: str) -> bool:
        """Whether the batch job produced an answer for this listing."""
        return (portal, listing_id) in self._answers

    def extract(self, title: str | None, description: str | None) -> TextFeatures:
        """Answer for the selected listing; empty features when there is none."""
        raw = self._answers.get(self._current) if self._current else None
        if raw is None:
            return TextFeatures()
        try:
            return to_text_features(json.loads(raw), self._hilfe)
        except (json.JSONDecodeError, ValueError):
            return TextFeatures()


def merge(regex: TextFeatures, llm: TextFeatures) -> TextFeatures:
    """Combine extractors: LLM values win where present; regex fills the gaps."""
    merged = regex.model_dump()
    for key, value in llm.model_dump().items():
        if key == "mietspiegel":
            merged["mietspiegel"] = {**regex.mietspiegel, **llm.mietspiegel}
        elif value is not None:
            merged[key] = value
    return TextFeatures(**merged)
