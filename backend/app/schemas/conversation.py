"""Conversation, message and pagination schemas for Phase 7."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.conversation import ConversationStatus, MessageRole
from app.schemas.chat import MemoryProposalResponse


class ConversationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=160)


class ConversationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=160)
    status: ConversationStatus | None = None

    @model_validator(mode="after")
    def require_change(self) -> "ConversationUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        return self


class ConversationResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)

    conversation_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime | None = None
    message_count: int = Field(ge=0)
    status: ConversationStatus
    metadata: dict[str, Any] = Field(default_factory=dict)
    last_message_preview: str | None = None


class CitationResponse(BaseModel):
    memory_id: str
    subject: str | None = None
    category: str | None = None
    attribute: str | None = None
    value: str | None = None
    status: str | None = None
    validity: dict[str, Any] = Field(default_factory=dict)
    source_text: str | None = None
    snippet: str | None = None


class MessageResponse(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)

    message_id: str
    conversation_id: str
    role: MessageRole
    content: str
    created_at: datetime
    response_status: str = "ok"
    intent: str | None = None
    citations: list[CitationResponse] = Field(default_factory=list)
    memory_proposals: list[MemoryProposalResponse] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ConversationHistoryResponse(BaseModel):
    conversation: ConversationResponse
    items: list[MessageResponse]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    limit: int = Field(ge=1)
    pages: int = Field(ge=0)
