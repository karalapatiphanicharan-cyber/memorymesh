"""Memory lifecycle: create, read, update, archive, stats."""

from __future__ import annotations

import re
from datetime import date, datetime, time, timezone
from typing import Any

from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database as MongoDatabase

from app.database.collections import MEMORIES, MEMORY_SOURCES
from app.models.event import EventType
from app.models.memory import HistoryChangeType, MemoryStatus
from app.schemas.memory import MemoryCreate, MemoryUpdate
from app.services.embedding_sync_service import (
    EmbeddingSyncService,
    embedding_content_changed,
)
from app.services.event_service import EventService
from app.services.history_service import HistoryService
from app.utils.exceptions import NotFoundError, ValidationAppError
from app.utils.object_id import new_id, utcnow
from app.utils.pagination import Page, Pagination
from app.utils.serializers import strip_object_id

SORT_FIELDS: dict[str, str] = {
    "updated_at": "updated_at",
    "created_at": "created_at",
    "confidence": "confidence",
    "attribute": "attribute",
    "subject": "subject",
}

SEARCH_FIELDS = ("subject", "attribute", "value", "context", "memory_id")


def _day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=timezone.utc)


def _day_end(value: date) -> datetime:
    return datetime.combine(value, time.max, tzinfo=timezone.utc)


class MemoryService:
    def __init__(
        self,
        database: MongoDatabase,
        events: EventService,
        history: HistoryService,
        embeddings: EmbeddingSyncService | None = None,
    ) -> None:
        self.database = database
        self.collection = database[MEMORIES]
        self.sources = database[MEMORY_SOURCES]
        self.events = events
        self.history = history
        self.embeddings = embeddings

    # ------------------------------------------------------------------ helpers
    def _source_id_for(
        self, memory_id: str, source: str, description: str
    ) -> str:
        source_id = new_id("src")
        self.sources.insert_one(
            {
                "source_id": source_id,
                "source_type": source,
                "source_reference": memory_id,
                "description": description or f"Memory created from {source}",
                "created_at": utcnow(),
            }
        )
        return source_id

    def find(self, memory_id: str) -> dict[str, Any] | None:
        document = self.collection.find_one({"memory_id": memory_id})
        return strip_object_id(document) if document else None

    def get(self, memory_id: str) -> dict[str, Any]:
        document = self.find(memory_id)
        if document is None:
            raise NotFoundError(
                f"Memory '{memory_id}' was not found", code="MEMORY_NOT_FOUND"
            )
        return document

    # ------------------------------------------------------------------ commands
    def create(
        self, payload: MemoryCreate, *, event_explanation: str | None = None
    ) -> dict[str, Any]:
        now = utcnow()
        memory_id = new_id("mem")

        valid_from = payload.valid_from or now
        valid_to = payload.valid_to
        if payload.status is MemoryStatus.CURRENT:
            valid_to = None
        elif valid_to is None:
            valid_to = now

        source_id = payload.source_id or self._source_id_for(
            memory_id, payload.source, payload.context
        )

        document = {
            "memory_id": memory_id,
            "subject": payload.subject,
            "attribute": payload.attribute,
            "value": payload.value,
            "category": payload.category.value,
            "context": payload.context,
            "confidence": payload.confidence,
            "source": payload.source,
            "source_id": source_id,
            "valid_from": valid_from,
            "valid_to": valid_to,
            "created_at": now,
            "updated_at": now,
            "status": payload.status.value,
        }
        self.collection.insert_one(document)

        stored = strip_object_id(document)
        self.history.record(
            memory_id,
            HistoryChangeType.CREATED,
            updated_data=stored,
            reason="Memory created through the API.",
            changed_at=now,
        )
        self.events.record(
            memory_id,
            EventType.CREATED,
            event_explanation
            or "Memory created and stored as a new assertion.",
            new_value=payload.value,
            source=payload.source,
            timestamp=now,
        )
        if self.embeddings is not None:
            self.embeddings.sync_memory(stored)
        return stored

    def update(self, memory_id: str, payload: MemoryUpdate) -> tuple[dict, dict]:
        existing = self.get(memory_id)
        now = utcnow()
        changes = payload.model_dump(exclude_unset=True)

        merged_from = changes.get("valid_from", existing.get("valid_from"))
        merged_to = changes.get("valid_to", existing.get("valid_to"))
        if merged_from and merged_to and merged_to < merged_from:
            raise ValidationAppError("valid_to must not precede valid_from")

        status_value = changes.get("status")
        if status_value is not None:
            status = MemoryStatus(status_value)
            changes["status"] = status.value
            if status is MemoryStatus.CURRENT:
                changes["valid_to"] = None
            elif merged_to is None:
                changes["valid_to"] = now

        changes["updated_at"] = now
        self.collection.update_one({"memory_id": memory_id}, {"$set": changes})
        updated = self.get(memory_id)

        value_changed = existing.get("value") != updated.get("value")
        change_type = (
            HistoryChangeType.REPLACED if value_changed else HistoryChangeType.UPDATED
        )
        self.history.record(
            memory_id,
            change_type,
            previous_data=existing,
            updated_data=updated,
            reason="Memory edited through the API; the previous snapshot was retained.",
            changed_at=now,
        )
        self.events.record(
            memory_id,
            EventType.REPLACED if value_changed else EventType.UPDATED,
            "Memory edited through the API.",
            previous_value=existing.get("value"),
            new_value=updated.get("value"),
            source=updated.get("source", "Manual entry"),
            timestamp=now,
        )
        if (
            self.embeddings is not None
            and embedding_content_changed(existing, updated)
        ):
            # Only changed content is re-embedded; the old vector is replaced.
            self.embeddings.sync_memory(updated)
        return existing, updated

    def archive(self, memory_id: str) -> dict[str, Any]:
        existing = self.get(memory_id)
        if existing.get("status") == MemoryStatus.ARCHIVED.value:
            return existing

        now = utcnow()
        changes = {
            "status": MemoryStatus.ARCHIVED.value,
            "valid_to": existing.get("valid_to") or now,
            "updated_at": now,
        }
        self.collection.update_one({"memory_id": memory_id}, {"$set": changes})
        archived = self.get(memory_id)

        self.history.record(
            memory_id,
            HistoryChangeType.ARCHIVED,
            previous_data=existing,
            updated_data=archived,
            reason="Soft-deleted: archived instead of removing the record.",
            changed_at=now,
        )
        self.events.record(
            memory_id,
            EventType.ARCHIVED,
            "Memory archived. It is retained for audit and excluded from active retrieval; relationships are kept.",
            previous_value=existing.get("value"),
            source=existing.get("source", "Manual entry"),
            timestamp=now,
        )
        return archived

    # ------------------------------------------------------------------ queries
    def list(
        self,
        pagination: Pagination,
        *,
        search: str | None = None,
        category: str | None = None,
        status: str | None = None,
        source: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        sort_by: str = "updated_at",
        sort_order: str = "desc",
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if search:
            pattern = re.escape(search.strip())
            query["$or"] = [
                {field: {"$regex": pattern, "$options": "i"}} for field in SEARCH_FIELDS
            ]
        if category:
            query["category"] = category
        if status:
            query["status"] = status
        if source:
            query["source"] = source
        if date_from or date_to:
            window: dict[str, datetime] = {}
            if date_from:
                window["$gte"] = _day_start(date_from)
            if date_to:
                window["$lte"] = _day_end(date_to)
            query["updated_at"] = window

        field = SORT_FIELDS.get(sort_by, "updated_at")
        direction = ASCENDING if sort_order.lower() == "asc" else DESCENDING

        total = self.collection.count_documents(query)
        cursor = (
            self.collection.find(query)
            .sort(field, direction)
            .skip(pagination.skip)
            .limit(pagination.limit)
        )
        return [strip_object_id(document) for document in cursor], total

    def all(self) -> list[dict[str, Any]]:
        return [
            strip_object_id(document)
            for document in self.collection.find({}).sort("updated_at", DESCENDING)
        ]

    def stats(self) -> dict[str, int]:
        counts = {status.value: 0 for status in MemoryStatus}
        for status in MemoryStatus:
            counts[status.value] = self.collection.count_documents(
                {"status": status.value}
            )
        total = self.collection.count_documents({})
        return {
            "total": total,
            "current": counts["current"],
            "historical": counts["historical"],
            "disputed": counts["disputed"],
            "archived": counts["archived"],
        }

    def history_for(self, memory_id: str) -> tuple[dict[str, Any], list[dict]]:
        memory = self.get(memory_id)
        return memory, self.history.list_for_memory(memory_id)

    def events_for(self, memory_id: str, pagination: Pagination) -> tuple[list[dict], int]:
        self.get(memory_id)
        return self.events.list(pagination, memory_id=memory_id, sort="desc")
