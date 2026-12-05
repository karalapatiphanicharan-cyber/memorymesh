"""Memory candidate domain vocabulary.

A candidate is an extracted fact awaiting human review. It is deliberately
separate from ``memories``: extraction never writes a memory directly, and a
candidate can only become a memory through an explicit approval.
"""

from enum import Enum


class CandidateStatus(str, Enum):
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class ExtractionMethod(str, Enum):
    OLLAMA = "ollama"
    RULES = "rules"


CANDIDATE_STATUSES: tuple[str, ...] = tuple(status.value for status in CandidateStatus)
EXTRACTION_METHODS: tuple[str, ...] = tuple(method.value for method in ExtractionMethod)

#: Document stored in ``memory_candidates``.
CANDIDATE_FIELDS: tuple[str, ...] = (
    "candidate_id",
    "subject",
    "attribute",
    "value",
    "category",
    "context",
    "source_text",
    "source_type",
    "confidence",
    "extraction_method",
    "temporal",
    "status",
    "created_at",
    "reviewed_at",
    "memory_id",
    "rejection_reason",
    # Phase 5 reasoning fields (optional for Phase 4 candidates).
    "decision_type",
    "decision_explanation",
    "decision_confidence",
    "requires_review",
    "review_status",
    "resolution_status",
    "resolved_at",
    "analysis_at",
    "matched_memory_ids",
    "affected_memory_ids",
    "matched_memories",
    "reasoning_factors",
    "temporal_analysis",
    "review_questions",
    "clarification",
)
