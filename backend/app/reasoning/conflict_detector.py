"""Classify the relation between a candidate and one matched memory."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.models.conflict import ConflictType
from app.reasoning.memory_matcher import MemoryMatch
from app.reasoning.similarity_rules import (
    cardinality,
    explicit_transition,
    is_refinement,
    normalized,
    source_mentions,
    text_cues,
)
from app.reasoning.temporal_reasoner import TemporalAssessment


@dataclass(frozen=True)
class Detection:
    conflict_type: ConflictType
    score: float
    evidence: tuple[str, ...]
    duplicate: bool = False
    refinement: bool = False
    explicit_change: bool = False
    negated: bool = False
    context_different: bool = False
    temporal_difference: bool = False


class ConflictDetector:
    def detect(
        self,
        incoming: dict[str, Any],
        match: MemoryMatch,
        temporal: TemporalAssessment,
    ) -> Detection:
        old_value = match.memory.get("value", "")
        new_value = incoming.get("value", "")
        source = incoming.get("source_text") or ""
        expression = temporal.expression or ""
        change_text = f"{source} {expression} {incoming.get('context', '')}"
        cues = text_cues(change_text)
        same_value = normalized(old_value) == normalized(new_value)
        explicit_change = explicit_transition(change_text, old_value, incoming.get("attribute", ""))
        mentions_old = source_mentions(change_text, old_value)
        context_different = not match.context_match
        temporal_difference = temporal.relation in {"disjoint", "backfill"}
        refinement = is_refinement(old_value, new_value)
        multi = cardinality(incoming.get("attribute", "")) == "multi"

        if same_value:
            if temporal_difference or context_different:
                return Detection(
                    conflict_type=ConflictType.ADDITIONAL,
                    score=0.86,
                    evidence=("same value in a different context or interval",),
                    context_different=context_different,
                    temporal_difference=temporal_difference,
                )
            return Detection(
                conflict_type=ConflictType.DUPLICATE,
                score=0.96,
                evidence=("same normalized subject, attribute and value",),
                duplicate=True,
            )

        if cues["stop"] or (cues["negation"] and mentions_old):
            return Detection(
                conflict_type=ConflictType.NEGATION,
                score=0.92 if mentions_old else 0.8,
                evidence=(
                    "the source contains explicit stop/negation language",
                    "the previous value is named in the source" if mentions_old else "change applies to the same functional attribute",
                ),
                explicit_change=True,
                negated=True,
            )

        if refinement:
            return Detection(
                conflict_type=ConflictType.REFINEMENT,
                score=0.88,
                evidence=("the incoming value keeps the old meaning and adds detail",),
                refinement=True,
            )

        if explicit_change:
            return Detection(
                conflict_type=ConflictType.SUPERSEDE,
                score=0.92 if temporal.sufficient else 0.8,
                evidence=(
                    "explicit change language",
                    "temporal evidence supports a transition" if temporal.sufficient else "no precise date; close at receipt time",
                ),
                explicit_change=True,
            )

        if temporal_difference:
            return Detection(
                conflict_type=ConflictType.TEMPORAL_DIFFERENCE,
                score=0.9,
                evidence=("the two validity windows do not overlap",),
                temporal_difference=True,
            )

        if context_different:
            return Detection(
                conflict_type=ConflictType.CONTEXT_DIFFERENCE,
                score=0.86,
                evidence=("the facts apply to different contexts",),
                context_different=True,
            )

        if multi:
            return Detection(
                conflict_type=ConflictType.ADDITIONAL,
                score=0.87,
                evidence=("a multi-valued attribute can hold both values",),
            )

        return Detection(
            conflict_type=ConflictType.CONTRADICTION,
            score=0.62,
            evidence=(
                "same functional attribute with different values",
                "no explicit change language or separating interval",
            ),
        )


def best_detection(
    detections: dict[str, Detection], matches: list[MemoryMatch]
) -> Detection | None:
    for match in matches:
        detection = detections.get(match.memory["memory_id"])
        if detection is not None:
            return detection
    return None
