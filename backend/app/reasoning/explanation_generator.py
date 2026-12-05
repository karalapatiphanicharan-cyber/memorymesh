"""Generate explanations from the actual evidence, never from a model guess."""

from __future__ import annotations

from typing import Any

from app.models.reasoning import DecisionType
from app.reasoning.memory_matcher import MemoryMatch
from app.reasoning.temporal_reasoner import TemporalAssessment


def _primary(matches: list[MemoryMatch]) -> MemoryMatch | None:
    return matches[0] if matches else None


def explain(
    decision: DecisionType,
    incoming: dict[str, Any],
    matches: list[MemoryMatch],
    temporal: TemporalAssessment,
    evidence: list[str],
) -> str:
    value = incoming.get("value", "")
    attribute = incoming.get("attribute", "attribute")
    primary = _primary(matches)

    if primary is None:
        return (
            f"No existing memory shares the subject and attribute “{attribute}”. "
            f"“{value}” is a new, independently valid fact."
        )

    old_value = primary.memory.get("value", "")
    if decision is DecisionType.REJECT:
        return (
            f"“{value}” repeats the existing {attribute.lower()} value “{old_value}” "
            "with no new context, interval or detail, so no new memory is needed."
        )

    if decision is DecisionType.REPLACE:
        when = ""
        if temporal.old_valid_to:
            when = (
                " The previous interval closes at "
                f"{temporal.old_valid_to.date().isoformat()}."
            )
        cue = (
            " The source explicitly marks a change"
            if "explicit change language" in evidence
            else " The new assertion supersedes the old value"
        )
        return (
            f"“{old_value}” and “{value}” describe the same {attribute.lower()} "
            f"for the same subject.{cue}. “{old_value}” is retained as history and "
            f"“{value}” becomes current.{when}"
        )

    if decision is DecisionType.MODIFY:
        return (
            f"“{value}” keeps the meaning of the existing {attribute.lower()} "
            f"“{old_value}” and adds detail. The existing record is amended, with "
            "the previous snapshot preserved in history and both sources kept."
        )

    joined_evidence = " ".join(evidence)
    if "multi-valued" in joined_evidence:
        return (
            f"The {attribute.lower()} attribute can hold both “{old_value}” and "
            f"“{value}” at the same time. Both records stay independently valid, "
            "linked as related rather than overwritten."
        )

    if temporal.relation in {"disjoint", "backfill"}:
        return (
            f"“{old_value}” and “{value}” cover different time periods. Both "
            "intervals are preserved, with neither value overwritten."
        )

    if not primary.context_match:
        return (
            f"“{old_value}” and “{value}” apply to different contexts. Both are "
            "kept, and the relationship records that they describe the same "
            "attribute."
        )

    return (
        f"“{old_value}” and “{value}” may both be valid: the source does not "
        "explicitly invalidate the previous value and the temporal evidence is "
        "insufficient. Both are kept for review rather than overwriting memory."
    )
