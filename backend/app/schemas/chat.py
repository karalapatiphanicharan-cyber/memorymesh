"""Chat request/response and memory-proposal schemas (Phase 7)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.conversation import ProposalKind, ProposalStatus
from app.models.memory import MemoryCategory, MemoryStatus
from app.models.reasoning import DecisionType
from app.retrieval.query_parser import TemporalMode


class ChatMessageRequest(BaseModel):
    """One user turn. The message length is bounded server-side."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=4000)
    # Supplied by the client so a retried request never stores a turn twice.
    client_message_id: str | None = Field(default=None, max_length=64)
    temporal_mode: TemporalMode = TemporalMode.AUTO
    use_llm: bool = True


class Citation(BaseModel):
    memory_id: str
    subject: str | None = None
    category: str | None = None
    attribute: str | None = None
    value: str | None = None
    status: str | None = None
    validity: dict[str, Any] = Field(default_factory=dict)
    source_text: str | None = None
    snippet: str | None = None


class ProposedMemory(BaseModel):
    model_config = ConfigDict(extra="ignore")

    subject: str
    attribute: str
    value: str
    category: MemoryCategory
    context: str = ""
    confidence: float = Field(ge=0.0, le=1.0)
    temporal: dict[str, Any] = Field(default_factory=dict)


class ExistingMemorySummary(BaseModel):
    memory_id: str
    subject: str | None = None
    attribute: str | None = None
    value: str | None = None
    category: str | None = None
    status: str | None = None
    valid_from: datetime | None = None
    valid_to: datetime | None = None


class MemoryProposalResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)

    proposal_id: str
    conversation_id: str
    kind: ProposalKind
    status: ProposalStatus
    proposed: ProposedMemory | None = None
    existing: list[ExistingMemorySummary] = Field(default_factory=list)
    analysis: dict[str, Any] = Field(default_factory=dict)
    conflict_type: str | None = None
    decision: DecisionType | None = None
    explanation: str | None = None
    requires_review: bool = False
    requires_confirmation: bool = False
    related: list[ExistingMemorySummary] = Field(default_factory=list)
    target_memory: ExistingMemorySummary | None = None
    candidate_id: str | None = None
    memory_id: str | None = None
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None = None
    message: str | None = None


class ProposalUpdateRequest(BaseModel):
    """Reviewer edits before approval; triggers a fresh Phase 5 analysis."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    subject: str | None = Field(default=None, min_length=1, max_length=120)
    attribute: str | None = Field(default=None, min_length=1, max_length=120)
    value: str | None = Field(default=None, min_length=1, max_length=2000)
    category: MemoryCategory | None = None
    context: str | None = Field(default=None, max_length=2000)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    temporal: dict[str, Any] | None = None

    @model_validator(mode="after")
    def require_change(self) -> "ProposalUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self


class ProposalApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # Optional reviewer override of the Phase 5 proposal. Omitted means the
    # analysed decision for an update, or a plain new memory for an addition.
    decision: DecisionType | None = None
    note: str | None = Field(default=None, max_length=500)


class ProposalRejectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reason: str | None = Field(default=None, max_length=500)


class ChatTurnResponse(BaseModel):
    conversation_id: str
    message_id: str
    user_message_id: str
    response: str
    intent: str
    citations: list[Citation] = Field(default_factory=list)
    memory_proposals: list[MemoryProposalResponse] = Field(default_factory=list)
    requires_confirmation: bool = False
    requires_clarification: bool = False
    clarification_question: str | None = None
    answer_source: Literal[
        "ollama", "retrieval_fallback", "no_evidence", "not_applicable"
    ] = "not_applicable"
    temporal_mode: str | None = None
    deduplicated: bool = False


class ProposalActionResponse(BaseModel):
    proposal: MemoryProposalResponse
    message: str
    memory_id: str | None = None
    affected_memory_ids: list[str] = Field(default_factory=list)
    conflict_ids: list[str] = Field(default_factory=list)
