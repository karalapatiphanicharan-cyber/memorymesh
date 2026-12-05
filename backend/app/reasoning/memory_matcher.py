"""Candidate-to-memory matching.

Matching is intentionally separate from decision making. A match means "this
may be about the same fact"; the conflict detector and decision engine decide
what to do with it. Category alone is never enough to match.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable

from app.reasoning.similarity_rules import (
    attribute_name,
    cardinality,
    contexts_compatible,
    normalized,
    value_similarity,
)


@dataclass(frozen=True)
class MemoryMatch:
    memory: dict[str, Any]
    score: float
    attribute_match: str
    value_similarity: float
    context_match: bool
    category_match: bool
    reasons: tuple[str, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "memory_id": self.memory["memory_id"],
            "subject": self.memory.get("subject", ""),
            "attribute": self.memory.get("attribute", ""),
            "value": self.memory.get("value", ""),
            "category": self.memory.get("category", "Other"),
            "context": self.memory.get("context", ""),
            "source": self.memory.get("source", ""),
            "status": self.memory.get("status", "current"),
            "valid_from": self.memory.get("valid_from"),
            "valid_to": self.memory.get("valid_to"),
            "score": round(self.score, 4),
            "reasons": list(self.reasons),
        }


class MemoryMatcher:
    def __init__(self, limit: int = 8) -> None:
        self.limit = max(1, min(limit, 50))

    def match(
        self,
        incoming: dict[str, Any],
        existing: Iterable[dict[str, Any]],
        *,
        exclude_ids: Iterable[str] = (),
    ) -> list[MemoryMatch]:
        excluded = set(exclude_ids)
        incoming_subject = normalized(incoming.get("subject", ""))
        incoming_attribute = attribute_name(incoming.get("attribute", ""))
        incoming_value = incoming.get("value", "")
        incoming_context = incoming.get("context", "")
        incoming_category = incoming.get("category")

        matches: list[MemoryMatch] = []
        for memory in existing:
            memory_id = memory.get("memory_id")
            if not memory_id or memory_id in excluded:
                continue
            if memory.get("status") == "archived":
                continue
            if normalized(memory.get("subject", "")) != incoming_subject:
                continue

            attribute = attribute_name(memory.get("attribute", ""))
            if not attribute or not incoming_attribute:
                continue

            value_sim = value_similarity(incoming_value, memory.get("value", ""))
            if attribute == incoming_attribute:
                attribute_match = "exact"
            elif attribute in incoming_attribute or incoming_attribute in attribute:
                attribute_match = "token"
            elif value_sim >= 0.75:
                attribute_match = "value"
            else:
                # Sharing a category is not evidence of the same fact.
                continue

            if attribute_match != "exact" and value_sim < 0.5:
                continue

            context_match = contexts_compatible(
                incoming_context, memory.get("context", "")
            )
            category_match = incoming_category == memory.get("category")

            score = (
                0.30
                + (0.35 if attribute_match == "exact" else 0.20)
                + (0.10 if category_match else 0.0)
                + (0.10 if context_match else 0.0)
                + 0.15 * value_sim
            )
            if score < 0.45:
                continue

            reasons: list[str] = ["same subject"]
            if attribute_match == "exact":
                reasons.append("same normalized attribute")
            elif attribute_match == "token":
                reasons.append("overlapping attribute terms")
            else:
                reasons.append("similar value")
            if value_sim == 1:
                reasons.append("identical normalized value")
            elif value_sim > 0:
                reasons.append("overlapping value tokens")
            if context_match:
                reasons.append("compatible context")
            else:
                reasons.append("different context")
            if cardinality(attribute) == "multi":
                reasons.append("multi-valued attribute")

            matches.append(
                MemoryMatch(
                    memory=memory,
                    score=min(round(score, 4), 1.0),
                    attribute_match=attribute_match,
                    value_similarity=value_sim,
                    context_match=context_match,
                    category_match=category_match,
                    reasons=tuple(reasons),
                )
            )

        matches.sort(key=lambda match: (match.score, match.value_similarity), reverse=True)
        return matches[: self.limit]
