"""Semantic search, answer and related-memory schemas."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.memory import MemoryCategory, MemoryStatus
from app.retrieval.query_parser import TemporalMode


class RetrievalFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    top_k: int = Field(default=5, ge=1, le=25)
    category: MemoryCategory | None = None
    status: MemoryStatus | None = None
    temporal_mode: TemporalMode = TemporalMode.AUTO
    # None uses RETRIEVAL_MIN_SIMILARITY from settings.
    min_similarity: float | None = Field(default=None, ge=0.0, le=1.0)
    date_from: datetime | None = None
    date_to: datetime | None = None
    include_archived: bool = False

    @model_validator(mode="after")
    def validate_window(self) -> "RetrievalFilters":
        if self.date_from and self.date_to and self.date_to < self.date_from:
            raise ValueError("date_to must not precede date_from")
        return self


class RetrievalSearchRequest(RetrievalFilters):
    query: str = Field(min_length=1, max_length=500)


class RetrievalAnswerRequest(RetrievalFilters):
    question: str = Field(min_length=1, max_length=500)
    use_llm: bool = True


class RetrievalSource(BaseModel):
    source: str | None = None
    source_id: str | None = None
    source_type: str | None = None
    reference: str | None = None
    source_text: str | None = None


class RetrievalResult(BaseModel):
    memory_id: str
    subject: str | None = None
    category: str | None = None
    attribute: str | None = None
    value: str | None = None
    context: str = ""
    status: str | None = None
    confidence: float | None = None
    validity: dict[str, Any] = Field(default_factory=dict)
    source: RetrievalSource = Field(default_factory=RetrievalSource)
    similarity_score: float
    ranking_score: float
    factors: dict[str, Any] = Field(default_factory=dict)


class RetrievalSearchResponse(BaseModel):
    query: str
    results: list[RetrievalResult]
    total: int = Field(ge=0)
    temporal_mode: str
    interpretation: dict[str, Any] = Field(default_factory=dict)
    embedding_model: str
    embedding_dimension: int | None = None
    threshold: float


class RetrievalAnswerResponse(BaseModel):
    question: str
    answer: str
    answer_source: Literal["ollama", "retrieval_fallback", "no_evidence"]
    evidence: list[RetrievalResult] = Field(default_factory=list)
    confidence_note: str
    memory_ids: list[str] = Field(default_factory=list)
    embedding_model: str
    temporal_mode: str


class RelatedMemoryItem(BaseModel):
    memory_id: str
    subject: str | None = None
    attribute: str | None = None
    value: str | None = None
    category: str | None = None
    status: str | None = None
    confidence: float | None = None
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    relation_type: str
    suggested: bool = False
    similarity_score: float | None = None


class RelatedMemoryResponse(BaseModel):
    memory_id: str
    related: list[RelatedMemoryItem]
    total: int = Field(ge=0)
    threshold: float
    semantic_enabled: bool
