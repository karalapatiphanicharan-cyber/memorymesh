"""Memory request and response schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.memory import MemoryCategory, MemoryStatus


class MemoryBase(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    subject: str = Field(min_length=1, max_length=120, examples=["User"])
    attribute: str = Field(min_length=1, max_length=120, examples=["Location"])
    value: str = Field(min_length=1, max_length=2000, examples=["Berlin, Germany"])
    category: MemoryCategory = Field(examples=["Personal"])
    context: str = Field(default="", max_length=2000)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    source: str = Field(default="Manual entry", min_length=1, max_length=64)
    source_id: str | None = Field(default=None, max_length=64)
    valid_from: datetime | None = None
    valid_to: datetime | None = None

    @model_validator(mode="after")
    def validate_interval(self) -> "MemoryBase":
        if self.valid_from and self.valid_to and self.valid_to < self.valid_from:
            raise ValueError("valid_to must not precede valid_from")
        return self


class MemoryCreate(MemoryBase):
    """Payload accepted by ``POST /api/memories``.

    ``status`` is optional so the Explorer form can create historical or
    archived records directly; the API default is ``current``.
    """

    status: MemoryStatus = MemoryStatus.CURRENT

    @model_validator(mode="after")
    def validate_status_interval(self) -> "MemoryCreate":
        if self.status in {MemoryStatus.HISTORICAL, MemoryStatus.ARCHIVED} and not self.valid_to:
            # The service closes the interval with the creation timestamp.
            return self
        return self


class MemoryUpdate(BaseModel):
    """Partial update; omitted fields keep their stored value."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    subject: str | None = Field(default=None, min_length=1, max_length=120)
    attribute: str | None = Field(default=None, min_length=1, max_length=120)
    value: str | None = Field(default=None, min_length=1, max_length=2000)
    category: MemoryCategory | None = None
    context: str | None = Field(default=None, max_length=2000)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    source: str | None = Field(default=None, min_length=1, max_length=64)
    source_id: str | None = Field(default=None, max_length=64)
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    status: MemoryStatus | None = None

    @model_validator(mode="after")
    def require_a_change(self) -> "MemoryUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided")
        if self.valid_from and self.valid_to and self.valid_to < self.valid_from:
            raise ValueError("valid_to must not precede valid_from")
        return self


class MemoryResponse(MemoryBase):
    """Public memory representation. Mongo ``_id`` is never exposed."""

    model_config = ConfigDict(extra="ignore", from_attributes=True)

    memory_id: str
    status: MemoryStatus
    created_at: datetime
    updated_at: datetime


class MemoryHistoryEntry(BaseModel):
    history_id: str
    memory_id: str
    previous_data: dict[str, Any] | None = None
    updated_data: dict[str, Any] | None = None
    change_type: str
    reason: str | None = None
    changed_at: datetime


class MemoryHistoryResponse(BaseModel):
    memory_id: str
    memory: MemoryResponse
    history: list[MemoryHistoryEntry]


class MemoryStatsResponse(BaseModel):
    total: int = Field(ge=0)
    current: int = Field(ge=0)
    historical: int = Field(ge=0)
    disputed: int = Field(ge=0)
    archived: int = Field(ge=0)
