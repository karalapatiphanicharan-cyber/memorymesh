"""Memory domain vocabulary and document shape."""

from enum import Enum


class MemoryStatus(str, Enum):
    CURRENT = "current"
    HISTORICAL = "historical"
    DISPUTED = "disputed"
    ARCHIVED = "archived"


class MemoryCategory(str, Enum):
    EDUCATION = "Education"
    SKILLS = "Skills"
    WORK = "Work"
    PROJECTS = "Projects"
    PREFERENCES = "Preferences"
    PERSONAL = "Personal"
    GOALS = "Goals"
    INTERESTS = "Interests"
    TECHNOLOGY = "Technology"
    OTHER = "Other"


class HistoryChangeType(str, Enum):
    CREATED = "CREATED"
    UPDATED = "UPDATED"
    REPLACED = "REPLACED"
    ARCHIVED = "ARCHIVED"
    CONFLICT_RESOLUTION = "CONFLICT_RESOLUTION"


MEMORY_STATUSES: tuple[str, ...] = tuple(status.value for status in MemoryStatus)
MEMORY_CATEGORIES: tuple[str, ...] = tuple(category.value for category in MemoryCategory)

#: Document stored in ``memories``.
MEMORY_FIELDS: tuple[str, ...] = (
    "memory_id",
    "subject",
    "attribute",
    "value",
    "category",
    "context",
    "confidence",
    "source",
    "source_id",
    "valid_from",
    "valid_to",
    "created_at",
    "updated_at",
    "status",
)
