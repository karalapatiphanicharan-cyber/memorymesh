"""Immutable memory history snapshots.

Every create, edit, archive and conflict resolution writes one row with the
previous and updated document snapshots. Rows are never modified or deleted by
the application.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pymongo.database import Database as MongoDatabase

from app.database.collections import MEMORY_HISTORY
from app.models.memory import HistoryChangeType
from app.utils.object_id import new_id, utcnow
from app.utils.serializers import strip_object_id


class HistoryService:
    def __init__(self, database: MongoDatabase) -> None:
        self.collection = database[MEMORY_HISTORY]

    def record(
        self,
        memory_id: str,
        change_type: HistoryChangeType,
        *,
        previous_data: dict[str, Any] | None = None,
        updated_data: dict[str, Any] | None = None,
        reason: str | None = None,
        changed_at: datetime | None = None,
    ) -> dict[str, Any]:
        document = {
            "history_id": new_id("hist"),
            "memory_id": memory_id,
            "previous_data": strip_object_id(previous_data) if previous_data else None,
            "updated_data": strip_object_id(updated_data) if updated_data else None,
            "change_type": change_type.value,
            "reason": reason,
            "changed_at": changed_at or utcnow(),
        }
        self.collection.insert_one(document)
        return strip_object_id(document)

    def list_for_memory(self, memory_id: str) -> list[dict[str, Any]]:
        cursor = self.collection.find({"memory_id": memory_id}).sort("changed_at", 1)
        return [strip_object_id(document) for document in cursor]

    def count(self) -> int:
        return self.collection.count_documents({})
