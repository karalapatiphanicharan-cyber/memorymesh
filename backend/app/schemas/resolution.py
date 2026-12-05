"""Resolution and clarification request/response models."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.models.reasoning import DecisionType
from app.schemas.candidate import CandidateResponse
from app.schemas.memory import MemoryResponse
from app.schemas.reasoning import ReasoningAnalysisResponse


class ReasoningResolveRequest(BaseModel):
    """Explicit decision required when the analysis needs review."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    decision: DecisionType | None = None
    note: str | None = Field(default=None, max_length=500)


class ReasoningConfirmRequest(ReasoningResolveRequest):
    """A human confirmation may apply the proposed decision as-is."""


class ReasoningClarifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    clarification: str = Field(min_length=1, max_length=2000)


class ReasoningResolutionResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    analysis: ReasoningAnalysisResponse
    candidate: CandidateResponse
    memory: MemoryResponse | None = None
    affected_memory_ids: list[str] = Field(default_factory=list)
    conflict_ids: list[str] = Field(default_factory=list)
    message: str
