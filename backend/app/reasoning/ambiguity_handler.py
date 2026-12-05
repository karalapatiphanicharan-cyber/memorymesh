"""Identify cases where a deterministic decision is not safe.

The handler never resolves anything. It produces reviewer questions that the
API and UI show alongside the candidate and the matched memories.
"""

from __future__ import annotations

import re
from typing import Any

from app.reasoning.decision_engine import DecisionResult
from app.reasoning.memory_matcher import MemoryMatch
from app.reasoning.similarity_rules import cardinality
from app.reasoning.temporal_reasoner import TemporalAssessment

_LOCATION_SPLIT = re.compile(r"\s+(?:and|or)\s+", re.IGNORECASE)


def review_questions(
    incoming: dict[str, Any],
    matches: list[MemoryMatch],
    decision: DecisionResult,
    temporal: TemporalAssessment,
) -> list[str]:
    # A rejected duplicate writes nothing, so there is no record choice to
    # clarify. Keeping REJECT auto-ready avoids forcing a pointless review.
    if decision.decision.value == "REJECT":
        return []

    questions: list[str] = []
    attribute = incoming.get("attribute", "")
    source = incoming.get("source_text", "")
    value = incoming.get("value", "")

    if cardinality(attribute) == "functional" and len(matches) > 1:
        questions.append(
            "Several existing memories share this attribute. Which record should "
            "this statement update, or are the contexts different?"
        )

    if attribute.lower() == "location":
        if _LOCATION_SPLIT.search(value) or (
            " and " in source.casefold() and source.casefold().count(" in ") >= 2
        ):
            questions.append(
                "This statement names more than one place. Are these separate "
                "residences, or did one replace the other?"
            )

    if decision.decision.value == "REPLACE" and temporal.relation == "unknown":
        questions.append(
            "When did the change happen? No explicit date was found, so the "
            "previous interval can only be closed at receipt time."
        )

    if decision.decision.value == "COEXIST" and decision.conflict_type == "contradiction":
        questions.append(
            "The source does not say the earlier value stopped being true. Should "
            "both values coexist, or did the new statement replace the old one?"
        )

    if matches and not matches[0].context_match:
        questions.append(
            "The contexts differ. Does the new fact apply to the same part of "
            "the user's life as the existing memory?"
        )

    if incoming.get("source_confidence") is not None:  # pragma: no cover
        questions.append("The source confidence is low; confirm the wording.")

    unique: list[str] = []
    for question in questions:
        if question not in unique:
            unique.append(question)
    return unique
