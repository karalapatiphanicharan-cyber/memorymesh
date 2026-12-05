"""Reasoning request and response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.reasoning import DecisionType, ResolutionStatus, ReviewStatus
from app.schemas.candidate import CandidateApproveRequest, CandidateResponse


class ReasoningAnalyzeRequest(CandidateApproveRequest):
    """Optional reviewer edits applied before the candidate is analysed.

    Sending a body is optional; without edits the stored candidate is compared
    with existing memories exactly as extracted.
    """


class MatchedMemoryResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    memory_id: str
    subject: str
    attribute: str
    value: str
    category: str
    context: str = ""
    source: str = ""
    status: str
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    score: float = Field(ge=0.0, le=1.0)
    reasons: list[str] = Field(default_factory=list)


class TemporalAnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    relation: str
    sufficient: bool
    expression: str | None = None
    new_valid_from: datetime | None = None
    new_valid_to: datetime | None = None
    old_valid_to: datetime | None = None
    reasons: list[str] = Field(default_factory=list)


class ReasoningAnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    candidate_id: str
    candidate: CandidateResponse
    decision: DecisionType
    confidence: float = Field(ge=0.0, le=1.0)
    requires_review: bool
    review_status: ReviewStatus
    resolution_status: ResolutionStatus
    explanation: str
    conflict_type: str
    matched_memories: list[MatchedMemoryResponse] = Field(default_factory=list)
    matched_memory_ids: list[str] = Field(default_factory=list)
    affected_memory_ids: list[str] = Field(default_factory=list)
    temporal: TemporalAnalysisResponse
    factors: dict[str, Any] = Field(default_factory=dict)
    review_questions: list[str] = Field(default_factory=list)
    analyzed_at: datetime
    resolved_at: datetime | None = None
    memory_id: str | None = None
    clarification: str | None = None
