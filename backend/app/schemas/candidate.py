"""Candidate response models and the review contract."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.candidate import CandidateStatus, ExtractionMethod
from app.models.memory import MemoryCategory
from app.models.reasoning import DecisionType, ResolutionStatus, ReviewStatus
from app.schemas.memory import MemoryResponse


class TemporalInfo(BaseModel):
    """When a fact is true in the world, not when we received it.

    Unknown parts stay ``None`` and ``temporal_expression`` preserves the
    original wording (``"last month"``), so no precise date is invented.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    valid_from: datetime | None = None
    valid_to: datetime | None = None
    temporal_expression: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def validate_interval(self) -> "TemporalInfo":
        if self.valid_from and self.valid_to and self.valid_to < self.valid_from:
            raise ValueError("valid_to must not precede valid_from")
        return self


class CandidateResponse(BaseModel):
    """Public candidate representation. Mongo ``_id`` is never exposed."""

    model_config = ConfigDict(extra="ignore", from_attributes=True)

    candidate_id: str
    subject: str
    attribute: str
    value: str
    category: MemoryCategory
    context: str = ""
    source_text: str
    source_type: str = "user_input"
    confidence: float = Field(ge=0.0, le=1.0)
    extraction_method: ExtractionMethod
    temporal: TemporalInfo = Field(default_factory=TemporalInfo)
    status: CandidateStatus
    created_at: datetime
    reviewed_at: datetime | None = None
    memory_id: str | None = None
    rejection_reason: str | None = None

    # Phase 5 reasoning state. Defaults keep Phase 4 candidates readable.
    decision_type: DecisionType | None = None
    decision_explanation: str | None = None
    decision_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    requires_review: bool = False
    review_status: ReviewStatus = ReviewStatus.NOT_ANALYZED
    resolution_status: ResolutionStatus = ResolutionStatus.UNRESOLVED
    resolved_at: datetime | None = None
    analysis_at: datetime | None = None
    matched_memory_ids: list[str] = Field(default_factory=list)
    affected_memory_ids: list[str] = Field(default_factory=list)
    matched_memories: list[dict[str, Any]] = Field(default_factory=list)
    reasoning_factors: dict[str, Any] = Field(default_factory=dict)
    temporal_analysis: dict[str, Any] | None = None
    review_questions: list[str] = Field(default_factory=list)
    clarification: str | None = None


class CandidateApproveRequest(BaseModel):
    """Optional reviewer edits applied before the memory is created."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    subject: str | None = Field(default=None, min_length=1, max_length=120)
    attribute: str | None = Field(default=None, min_length=1, max_length=120)
    value: str | None = Field(default=None, min_length=1, max_length=2000)
    category: MemoryCategory | None = None
    context: str | None = Field(default=None, max_length=2000)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    temporal: TemporalInfo | None = None


class CandidateRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str | None = Field(default=None, max_length=500)


class CandidateApprovalResponse(BaseModel):
    candidate: CandidateResponse
    memory: MemoryResponse
