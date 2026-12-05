"""Append-only audit events.

Events are only ever inserted. No update or delete route exists for them, and
services never mutate a stored event.
"""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Any

from pymongo.database import Database as MongoDatabase

from app.database.collections import MEMORY_EVENTS
from app.models.event import EventType
from app.utils.exceptions import NotFoundError
from app.utils.object_id import new_id, utcnow
from app.utils.pagination import Pagination, Page
from app.utils.serializers import strip_object_id


def _day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=timezone.utc)


def _day_end(value: date) -> datetime:
    return datetime.combine(value, time.max, tzinfo=timezone.utc)


class EventService:
    def __init__(self, database: MongoDatabase) -> None:
        self.collection = database[MEMORY_EVENTS]

    def record(
        self,
        memory_id: str,
        event_type: EventType,
        explanation: str,
        *,
        previous_value: str | None = None,
        new_value: str | None = None,
        source: str = "Manual entry",
        timestamp: datetime | None = None,
    ) -> dict[str, Any]:
        document = {
            "event_id": new_id("evt"),
            "memory_id": memory_id,
            "event_type": event_type.value,
            "previous_value": previous_value,
            "new_value": new_value,
            "explanation": explanation,
            "source": source,
            "timestamp": timestamp or utcnow(),
        }
        self.collection.insert_one(document)
        return strip_object_id(document)

    def list(
        self,
        pagination: Pagination,
        *,
        event_type: str | None = None,
        memory_id: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        sort: str = "desc",
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if event_type:
            query["event_type"] = event_type
        if memory_id:
            query["memory_id"] = memory_id
        if date_from or date_to:
            window: dict[str, datetime] = {}
            if date_from:
                window["$gte"] = _day_start(date_from)
            if date_to:
                window["$lte"] = _day_end(date_to)
            query["timestamp"] = window

        direction = -1 if sort.lower() != "asc" else 1
        total = self.collection.count_documents(query)
        cursor = (
            self.collection.find(query)
            .sort("timestamp", direction)
            .skip(pagination.skip)
            .limit(pagination.limit)
        )
        return [strip_object_id(document) for document in cursor], total

    def get(self, event_id: str) -> dict[str, Any]:
        document = self.collection.find_one({"event_id": event_id})
        if document is None:
            raise NotFoundError(f"Event '{event_id}' was not found", code="EVENT_NOT_FOUND")
        return strip_object_id(document)

    def for_memory(self, memory_id: str) -> list[dict[str, Any]]:
        cursor = self.collection.find({"memory_id": memory_id}).sort("timestamp", 1)
        return [strip_object_id(document) for document in cursor]
