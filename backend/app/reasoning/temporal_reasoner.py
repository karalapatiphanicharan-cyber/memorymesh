"""Temporal reasoning for incoming candidates.

Only explicit temporal information is resolved. An unknown expression keeps its
wording and leaves boundaries empty; a newer record alone never closes an old
interval. This module answers "do these two facts overlap in world time?" and
proposes the old interval boundary when an explicit transition exists.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from app.extraction.date_extractor import extract_temporal
from app.reasoning.similarity_rules import text_cues
from app.utils.object_id import utcnow


def _moment(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
    return None


@dataclass(frozen=True)
class TemporalAssessment:
    relation: str
    sufficient: bool
    expression: str | None = None
    new_valid_from: datetime | None = None
    new_valid_to: datetime | None = None
    old_valid_to: datetime | None = None
    reasons: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _candidate_window(incoming: dict[str, Any]) -> tuple[datetime | None, datetime | None, str | None]:
    temporal = incoming.get("temporal") or {}
    valid_from = _moment(temporal.get("valid_from")) or _moment(incoming.get("valid_from"))
    valid_to = _moment(temporal.get("valid_to")) or _moment(incoming.get("valid_to"))
    expression = temporal.get("temporal_expression") or incoming.get("temporal_expression")
    if not expression:
        source = incoming.get("source_text") or ""
        extracted = extract_temporal(source)
        if extracted.valid_from or extracted.valid_to or extracted.temporal_expression:
            valid_from = valid_from or _moment(extracted.valid_from)
            valid_to = valid_to or _moment(extracted.valid_to)
            expression = expression or extracted.temporal_expression
    return valid_from, valid_to, expression


class TemporalReasoner:
    def assess(
        self,
        incoming: dict[str, Any],
        existing: dict[str, Any] | None,
        *,
        now: datetime | None = None,
    ) -> TemporalAssessment:
        moment = (now or utcnow()).astimezone(UTC)
        new_from, new_to, expression = _candidate_window(incoming)
        source = " ".join(
            part
            for part in (
                incoming.get("source_text") or "",
                incoming.get("context") or "",
                expression or "",
            )
            if part
        )
        cues = text_cues(source)

        if existing is None:
            past = bool(new_to and new_to < moment)
            return TemporalAssessment(
                relation="historical" if past else "current",
                sufficient=bool(new_from or new_to or expression),
                expression=expression,
                new_valid_from=new_from,
                new_valid_to=new_to,
                reasons=(
                    ("candidate interval is already in the past",)
                    if past
                    else ("no existing memory to compare",)
                ),
            )

        old_from = _moment(existing.get("valid_from"))
        old_to = _moment(existing.get("valid_to"))
        old_open = existing.get("status") == "current" and old_to is None

        if new_to and new_to < moment:
            return TemporalAssessment(
                relation="backfill",
                sufficient=True,
                expression=expression,
                new_valid_from=new_from,
                new_valid_to=new_to,
                reasons=("candidate describes a completed historical interval",),
            )

        if new_from and old_to and new_from >= old_to:
            return TemporalAssessment(
                relation="disjoint",
                sufficient=True,
                expression=expression,
                new_valid_from=new_from,
                new_valid_to=new_to,
                reasons=("candidate starts after the existing interval ended",),
            )

        if new_from and old_open:
            boundary = new_from
            if old_from and boundary < old_from:
                boundary = moment
            return TemporalAssessment(
                relation="transition",
                sufficient=True,
                expression=expression,
                new_valid_from=new_from,
                old_valid_to=boundary,
                reasons=("candidate supplies a start date for the new value",),
            )

        if cues["stop"] or cues["change"]:
            return TemporalAssessment(
                relation="transition",
                sufficient=True,
                expression=expression,
                new_valid_from=new_from or moment,
                old_valid_to=moment,
                reasons=("explicit change language closes the previous interval at receipt time",),
            )

        if new_from and old_from and not old_open:
            return TemporalAssessment(
                relation="disjoint",
                sufficient=True,
                expression=expression,
                new_valid_from=new_from,
                new_valid_to=new_to,
                reasons=("both facts have explicit non-overlapping start dates",),
            )

        if new_from and old_open and (not old_from or new_from > old_from):
            return TemporalAssessment(
                relation="transition",
                sufficient=True,
                expression=expression,
                new_valid_from=new_from,
                old_valid_to=new_from,
                reasons=("new start date is later than the existing record",),
            )

        if expression:
            return TemporalAssessment(
                relation="unknown",
                sufficient=False,
                expression=expression,
                new_valid_from=new_from,
                new_valid_to=new_to,
                reasons=("the temporal expression is not precise enough to close an interval",),
            )

        return TemporalAssessment(
            relation="unknown",
            sufficient=False,
            expression=None,
            new_valid_from=new_from,
            new_valid_to=new_to,
            reasons=("no temporal evidence; both facts may overlap",),
        )
