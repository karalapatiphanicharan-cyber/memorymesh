"""Reasoning domain vocabulary.

``NEEDS_REVIEW`` is deliberately a review status, not a fifth decision. The
decision engine can only propose REPLACE, MODIFY, COEXIST or REJECT.
"""

from enum import Enum


class DecisionType(str, Enum):
    REPLACE = "REPLACE"
    MODIFY = "MODIFY"
    COEXIST = "COEXIST"
    REJECT = "REJECT"


class ReviewStatus(str, Enum):
    NOT_ANALYZED = "not_analyzed"
    AUTO_READY = "auto_ready"
    NEEDS_REVIEW = "needs_review"
    RESOLVED = "resolved"
    REJECTED = "rejected"
    FAILED = "failed"


class ResolutionStatus(str, Enum):
    UNRESOLVED = "unresolved"
    APPLYING = "applying"
    RESOLVED = "resolved"
    REJECTED = "rejected"
    FAILED = "failed"


DECISION_TYPES: tuple[str, ...] = tuple(item.value for item in DecisionType)
REVIEW_STATUSES: tuple[str, ...] = tuple(item.value for item in ReviewStatus)
RESOLUTION_STATUSES: tuple[str, ...] = tuple(
    item.value for item in ResolutionStatus
)
