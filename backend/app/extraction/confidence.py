"""Transparent confidence heuristics.

These scores are not calibrated probabilities. They describe how directly a
fact is supported by the message: an explicit rule match or a verbatim span is
stronger than a value that only overlaps the source. Model-reported confidence
is deliberately ignored so a local LLM cannot inflate a score.
"""

from __future__ import annotations

EXPLICIT_STATEMENT = 0.92
LISTED_FACT = 0.9
SUPPORTED_BY_MODEL = 0.85
PARTIAL_SUPPORT = 0.65
AMBIGUOUS = 0.5


def for_rule(score: float = EXPLICIT_STATEMENT) -> float:
    return round(max(0.0, min(1.0, score)), 2)


def for_llm(value: str, source_text: str, message: str) -> float:
    """Score an LLM fact by evidence, never by the model's own confidence."""
    from app.extraction.normalizer import is_grounded

    if is_grounded(value, source_text):
        return SUPPORTED_BY_MODEL
    if is_grounded(value, message):
        return PARTIAL_SUPPORT
    return AMBIGUOUS


def label(confidence: float) -> str:
    if confidence >= 0.85:
        return "explicit"
    if confidence >= 0.65:
        return "supported"
    return "ambiguous"
