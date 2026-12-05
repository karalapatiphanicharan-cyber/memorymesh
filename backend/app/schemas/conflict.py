"""Conflict request and response schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.conflict import (
    ConflictAction,
    ConflictDecision,
    ConflictStatus,
    ConflictType,
)


class ConflictCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    old_memory_id: str = Field(min_length=1, max_length=64)
    new_memory_id: str = Field(min_length=1, max_length=64)
    conflict_type: ConflictType = ConflictType.CONTRADICTION
    explanation: str = Field(min_length=1, max_length=2000)
    suggested_action: ConflictAction | None = None
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def reject_self_conflict(self) -> "ConflictCreate":
        if self.old_memory_id == self.new_memory_id:
            raise ValueError("A conflict requires two different memories")
        return self


class ConflictUpdate(BaseModel):
    """Reviewer command: resolve with a decision, dispute, or reject."""

    model_config = ConfigDict(extra="forbid")

    action: ConflictDecision
    resolution: ConflictAction | None = None
    note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_resolution(self) -> "ConflictUpdate":
        if self.action is ConflictDecision.RESOLVE and self.resolution is None:
            raise ValueError("resolution is required when action is 'resolve'")
        if self.action is not ConflictDecision.RESOLVE and self.resolution is not None:
            raise ValueError("resolution is only valid when action is 'resolve'")
        return self


class ConflictResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    conflict_id: str
    old_memory_id: str
    new_memory_id: str
    conflict_type: str
    explanation: str
    suggested_action: str | None = None
    status: ConflictStatus
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    resolution: str | None = None
    reviewed_by: str | None = None
    created_at: datetime
    detected_at: datetime
    resolved_at: datetime | None = None
    note: str | None = None
    decision_type: str | None = None
    decision_explanation: str | None = None
    decision_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    requires_review: bool = False
    resolution_status: str | None = None


class ConflictStatsResponse(BaseModel):
    total: int = Field(ge=0)
    pending: int = Field(ge=0)
    resolved: int = Field(ge=0)
    disputed: int = Field(ge=0)
    rejected: int = Field(ge=0)


class ConflictResolutionResponse(BaseModel):
    conflict: ConflictResponse
    message: str
    affected_memory_ids: list[str]
