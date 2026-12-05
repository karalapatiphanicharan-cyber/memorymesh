"""Audit event schemas."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.event import EventType


class EventResponse(BaseModel):
    event_id: str
    memory_id: str
    event_type: EventType
    previous_value: str | None = None
    new_value: str | None = None
    explanation: str
    source: str
    timestamp: datetime


class EventCreate(BaseModel):
    """Internal shape used by services; not exposed as a route body."""

    memory_id: str
    event_type: EventType
    previous_value: str | None = None
    new_value: str | None = None
    explanation: str = Field(min_length=1, max_length=1000)
    source: str = Field(default="Manual entry", min_length=1, max_length=64)
