"""Evaluation run used by the CLI and the nightly cluster job."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.extraction.base import TextFeatures
from mietcheck.extraction.llm_batch_io import read_answers
from mietcheck.extraction.llm_extractor import PrecomputedLLMExtractor, merge
from mietcheck.extraction.regex_extractor import RegexExtractor
from mietcheck.labels.evaluate import disagreements, scores


def evaluate_extractors(
    labels: dict[tuple[str, str], dict[str, str]],
    sample: pd.DataFrame,
    llm_dir: Path,
    hilfe: Orientierungshilfe,
) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """Scores and disagreements of regex and LLM against ``labels``.

    Returns (scores, disagreements, number of labelled listings with an LLM answer).
    """
    texts = {
        (str(r.portal), str(r.listing_id)): (str(r.title), str(r.description))
        for r in sample.itertuples()
    }
    regex = RegexExtractor()
    llm = PrecomputedLLMExtractor(read_answers(llm_dir), hilfe)

    def run_regex(portal: str, listing_id: str) -> TextFeatures:
        return regex.extract(*texts[(portal, listing_id)])

    def run_llm(portal: str, listing_id: str) -> TextFeatures:
        llm.select(portal, listing_id)
        return llm.extract(None, None)

    def run_combined(portal: str, listing_id: str) -> TextFeatures:
        """What the pipeline uses: LLM answers merged over the regex baseline."""
        return merge(run_regex(portal, listing_id), run_llm(portal, listing_id))

    covered = {k: v for k, v in labels.items() if llm.has_answer(*k) and k in texts}
    predictors = {"regex": run_regex, "llm": run_llm, "llm+regex": run_combined}
    return scores(covered, predictors), disagreements(covered, predictors, texts), len(covered)
