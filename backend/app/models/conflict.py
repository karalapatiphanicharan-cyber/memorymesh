"""Conflict domain vocabulary and decision model."""

from enum import Enum


class ConflictType(str, Enum):
    CONTRADICTION = "contradiction"
    REFINEMENT = "refinement"
    NEGATION = "negation"
    SUPERSEDE = "supersede"
    DUPLICATE = "duplicate"
    ADDITIONAL = "additional"
    CONTEXT_DIFFERENCE = "context_difference"
    TEMPORAL_DIFFERENCE = "temporal_difference"


class ConflictStatus(str, Enum):
    PENDING = "pending"
    RESOLVED = "resolved"
    DISPUTED = "disputed"
    REJECTED = "rejected"


class ConflictAction(str, Enum):
    REPLACE = "REPLACE"
    MODIFY = "MODIFY"
    COEXIST = "COEXIST"
    REJECT = "REJECT"


class ConflictDecision(str, Enum):
    """Reviewer commands accepted by ``PATCH /api/conflicts/{id}``."""

    RESOLVE = "resolve"
    DISPUTE = "dispute"
    REJECT = "reject"


CONFLICT_TYPES: tuple[str, ...] = tuple(item.value for item in ConflictType)
CONFLICT_STATUSES: tuple[str, ...] = tuple(item.value for item in ConflictStatus)
CONFLICT_ACTIONS: tuple[str, ...] = tuple(item.value for item in ConflictAction)
