"""Choose REPLACE, MODIFY, COEXIST or REJECT from match evidence.

The engine is deterministic and returns a separate review flag. ``NEEDS_REVIEW``
is never a decision value.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.models.reasoning import DecisionType
from app.reasoning.conflict_detector import Detection
from app.reasoning.explanation_generator import explain
from app.reasoning.memory_matcher import MemoryMatch
from app.reasoning.similarity_rules import cardinality
from app.reasoning.temporal_reasoner import TemporalAssessment


@dataclass(frozen=True)
class DecisionConfig:
    auto_resolve_threshold: float = 0.85
    review_threshold: float = 0.65


@dataclass(frozen=True)
class DecisionResult:
    decision: DecisionType
    confidence: float
    requires_review: bool
    conflict_type: str
    explanation: str
    affected_memory_ids: list[str] = field(default_factory=list)
    factors: dict[str, Any] = field(default_factory=dict)


class DecisionEngine:
    def __init__(self, config: DecisionConfig | None = None) -> None:
        self.config = config or DecisionConfig()

    def _confidence(self, detection: Detection, incoming: dict[str, Any]) -> float:
        source_confidence = float(incoming.get("confidence", 0.8))
        # Evidence strength, not the model's own probability.
        return round(min(detection.score, 0.6 + 0.4 * source_confidence), 2)

    def decide(
        self,
        incoming: dict[str, Any],
        matches: list[MemoryMatch],
        detections: dict[str, Detection],
        temporal: TemporalAssessment,
    ) -> DecisionResult:
        if not matches:
            return DecisionResult(
                decision=DecisionType.COEXIST,
                confidence=0.9,
                requires_review=False,
                conflict_type="additional",
                explanation=explain(
                    DecisionType.COEXIST, incoming, [], temporal, []
                ),
                affected_memory_ids=[],
                factors={
                    "match_count": 0,
                    "temporal_relation": temporal.relation,
                    "attribute_cardinality": cardinality(incoming.get("attribute", "")),
                },
            )

        primary = matches[0]
        detection = detections.get(primary.memory["memory_id"])
        if detection is None:  # pragma: no cover - detector always returns one
            raise ValueError("A matched memory has no detection")

        evidence = list(detection.evidence)
        confidence = self._confidence(detection, incoming)
        requires_review = confidence < self.config.auto_resolve_threshold
        affected = [primary.memory["memory_id"]]

        if detection.duplicate:
            decision = DecisionType.REJECT
        elif detection.explicit_change:
            decision = DecisionType.REPLACE
            if len(matches) > 1:
                requires_review = True
                evidence.append("multiple related memories make the replacement ambiguous")
            if not temporal.sufficient:
                requires_review = True
                evidence.append("the transition has no precise temporal support")
        elif detection.refinement:
            decision = DecisionType.MODIFY
        elif detection.temporal_difference or detection.context_different:
            decision = DecisionType.COEXIST
            affected = [match.memory["memory_id"] for match in matches]
        elif detection.conflict_type.value == "additional":
            decision = DecisionType.COEXIST
            affected = [match.memory["memory_id"] for match in matches]
        else:
            decision = DecisionType.COEXIST
            requires_review = True
            evidence.append("contradictory values are preserved pending clarification")

        if confidence < self.config.review_threshold:
            requires_review = True

        explanation = explain(decision, incoming, matches, temporal, evidence)
        factors = {
            "match_count": len(matches),
            "primary_match_score": primary.score,
            "attribute_match": primary.attribute_match,
            "value_similarity": primary.value_similarity,
            "context_match": primary.context_match,
            "category_match": primary.category_match,
            "attribute_cardinality": cardinality(incoming.get("attribute", "")),
            "temporal_relation": temporal.relation,
            "temporal_sufficient": temporal.sufficient,
            "conflict_type": detection.conflict_type.value,
            "evidence": evidence,
            "auto_resolve_threshold": self.config.auto_resolve_threshold,
            "review_threshold": self.config.review_threshold,
        }
        return DecisionResult(
            decision=decision,
            confidence=confidence,
            requires_review=requires_review,
            conflict_type=detection.conflict_type.value,
            explanation=explanation,
            affected_memory_ids=affected,
            factors=factors,
        )
