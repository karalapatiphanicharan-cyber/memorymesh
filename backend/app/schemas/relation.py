"""Relationship request and response schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.relation import RelationType


class RelationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source_memory_id: str = Field(min_length=1, max_length=64)
    target_memory_id: str = Field(min_length=1, max_length=64)
    relation_type: RelationType


class RelationResponse(BaseModel):
    relation_id: str
    source_memory_id: str
    target_memory_id: str
    relation_type: RelationType
    created_at: datetime
