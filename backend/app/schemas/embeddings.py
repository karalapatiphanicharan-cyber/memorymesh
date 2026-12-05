"""Embedding administration schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class EmbeddingGenerateResponse(BaseModel):
    memory_id: str
    status: str
    model_name: str
    embedding_dimension: int | None = None
    content_hash: str | None = None
    updated_at: datetime | None = None


class EmbeddingStatusResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    model_name: str
    embedding_dimension: int | None = None
    device: str
    memories_total: int = Field(ge=0)
    memories_embedded: int = Field(ge=0)
    memories_missing: int = Field(ge=0)
    memories_stale: int = Field(ge=0)
    orphaned_records: int = Field(ge=0)
    model: dict[str, Any] = Field(default_factory=dict)


class EmbeddingBackfillRequest(BaseModel):
    force: bool = False
    limit: int = Field(default=500, ge=1, le=2000)


class EmbeddingBackfillResponse(BaseModel):
    processed: int = Field(ge=0)
    created: int = Field(ge=0)
    updated: int = Field(ge=0)
    unchanged: int = Field(ge=0)
    failed: int = Field(ge=0)
    errors: list[dict[str, Any]] = Field(default_factory=list)
    model_name: str
    embedding_dimension: int | None = None
