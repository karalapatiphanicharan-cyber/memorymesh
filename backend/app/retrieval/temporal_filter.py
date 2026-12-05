"""Validity-aware filtering built on the Phase 5 temporal fields.

``valid_from`` / ``valid_to`` are used when present. Missing dates are never
invented: an open interval is treated as current, and an unknown interval is
kept when the mode is ``ALL`` so uncertainty is preserved rather than dropped.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

from app.retrieval.query_parser import TemporalMode

ARCHIVED = "archived"


def _moment(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return None


def validity_window(memory: Mapping[str, Any]) -> tuple[datetime | None, datetime | None]:
    return _moment(memory.get("valid_from")), _moment(memory.get("valid_to"))


def is_current(memory: Mapping[str, Any], at: datetime | None = None) -> bool:
    if memory.get("status") == ARCHIVED:
        return False
    moment = at or datetime.now(timezone.utc)
    _, valid_to = validity_window(memory)
    return valid_to is None or valid_to > moment


def is_historical(memory: Mapping[str, Any], at: datetime | None = None) -> bool:
    if memory.get("status") == ARCHIVED:
        return False
    moment = at or datetime.now(timezone.utc)
    valid_from, valid_to = validity_window(memory)
    if memory.get("status") == "historical":
        return True
    return valid_to is not None and valid_to <= moment and (
        valid_from is None or valid_from <= moment
    )


def overlaps(
    memory: Mapping[str, Any],
    date_from: datetime | None,
    date_to: datetime | None,
) -> bool:
    if date_from is None and date_to is None:
        return True
    valid_from, valid_to = validity_window(memory)
    # Unknown interval: keep the record and let the caller present uncertainty.
    if valid_from is None and valid_to is None:
        return True
    start = valid_from or datetime.min.replace(tzinfo=timezone.utc)
    end = valid_to or datetime.max.replace(tzinfo=timezone.utc)
    window_end = date_to or datetime.max.replace(tzinfo=timezone.utc)
    window_start = date_from or datetime.min.replace(tzinfo=timezone.utc)
    return start <= window_end and end >= window_start


def matches_temporal_mode(
    memory: Mapping[str, Any],
    mode: TemporalMode | str,
    *,
    at: datetime | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> bool:
    if memory.get("status") == ARCHIVED:
        return False
    resolved = TemporalMode(mode) if not isinstance(mode, TemporalMode) else mode
    if resolved is TemporalMode.AUTO:
        resolved = TemporalMode.ALL

    if not overlaps(memory, date_from, date_to):
        return False
    if resolved is TemporalMode.CURRENT:
        return is_current(memory, at)
    if resolved is TemporalMode.HISTORICAL:
        return is_historical(memory, at)
    return True


def validity_payload(memory: Mapping[str, Any], at: datetime | None = None) -> dict[str, Any]:
    valid_from, valid_to = validity_window(memory)
    return {
        "valid_from": valid_from.isoformat() if valid_from else None,
        "valid_to": valid_to.isoformat() if valid_to else None,
        "is_current": is_current(memory, at),
        "is_historical": is_historical(memory, at),
        "known": valid_from is not None or valid_to is not None,
        "status": memory.get("status"),
    }
