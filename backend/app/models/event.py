"""Audit event domain vocabulary."""

from enum import Enum


class EventType(str, Enum):
    CREATED = "CREATED"
    UPDATED = "UPDATED"
    REPLACED = "REPLACED"
    CONFLICT_DETECTED = "CONFLICT_DETECTED"
    CONFLICT_RESOLVED = "CONFLICT_RESOLVED"
    ARCHIVED = "ARCHIVED"


EVENT_TYPES: tuple[str, ...] = tuple(event.value for event in EventType)
