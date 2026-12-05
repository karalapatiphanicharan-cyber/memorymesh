"""Small, transparent reranker.

``ranking_score = similarity + capped metadata bonus`` where the bonus only
applies to candidates that already passed the similarity threshold. Bonuses can
reorder relevant memories; they can never promote an unrelated one, because
candidates below the threshold are removed before ranking. Scores are relevance
signals, not calibrated probabilities.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Mapping

from app.retrieval.query_parser import ParsedQuery, TemporalMode
from app.retrieval.semantic_search import SemanticCandidate
from app.retrieval.temporal_filter import is_historical

MAX_METADATA_BONUS = 0.15


@dataclass
class RerankerWeights:
    exact_subject: float = 0.04
    exact_attribute: float = 0.04
    category_match: float = 0.03
    current_validity: float = 0.02
    confidence: float = 0.03
    value_overlap: float = 0.05


@dataclass
class RankedMemory:
    memory: dict[str, Any]
    similarity: float
    ranking_score: float
    factors: dict[str, Any] = field(default_factory=dict)


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z0-9]+", text.casefold()) if len(token) > 1}


class Reranker:
    def __init__(self, weights: RerankerWeights | None = None) -> None:
        self.weights = weights or RerankerWeights()

    def rank(
        self,
        query: ParsedQuery,
        candidates: list[SemanticCandidate],
    ) -> list[RankedMemory]:
        if not candidates:
            return []

        query_tokens = _tokens(query.text)
        subject_tokens = set()
        attribute_tokens = set()
        if query.category:
            # Category hints also act as weak attribute hints ("university").
            subject_tokens = _tokens(query.category)

        ranked: list[RankedMemory] = []
        for candidate in candidates:
            memory = candidate.memory
            factors: dict[str, Any] = {"semantic_similarity": round(candidate.similarity, 4)}
            bonus = 0.0

            memory_subject = _tokens(str(memory.get("subject", "")))
            memory_attribute = _tokens(str(memory.get("attribute", "")))
            value_tokens = _tokens(str(memory.get("value", "")))

            if query_tokens & memory_subject:
                bonus += self.weights.exact_subject
                factors["subject_match"] = True
            if query_tokens & memory_attribute or subject_tokens & memory_attribute:
                bonus += self.weights.exact_attribute
                factors["attribute_match"] = True
            exact_value = str(memory.get("value", "")).casefold() in query.text.casefold()
            overlap = query_tokens & value_tokens
            if exact_value or len(overlap) >= 2:
                bonus += self.weights.value_overlap
                factors["value_match"] = True
            if query.category and memory.get("category") == query.category:
                bonus += self.weights.category_match
                factors["category_match"] = True

            historical = is_historical(memory)
            factors["historical"] = historical
            if not historical and query.temporal_mode is not TemporalMode.HISTORICAL:
                bonus += self.weights.current_validity
                factors["current_bonus"] = True

            try:
                confidence = float(memory.get("confidence") or 0.0)
            except (TypeError, ValueError):
                confidence = 0.0
            bonus += self.weights.confidence * max(0.0, min(confidence, 1.0))
            factors["confidence"] = round(confidence, 3)

            bonus = round(min(bonus, MAX_METADATA_BONUS), 4)
            factors["metadata_bonus"] = bonus
            score = round(min(1.0, candidate.similarity + bonus), 4)
            factors["ranking_score"] = score
            ranked.append(
                RankedMemory(
                    memory=memory,
                    similarity=round(candidate.similarity, 4),
                    ranking_score=score,
                    factors=factors,
                )
            )

        ranked.sort(
            key=lambda item: (item.ranking_score, item.similarity), reverse=True
        )
        return ranked
