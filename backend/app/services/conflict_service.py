"""Conflict records and reviewer decisions.

Conflict detection is explicitly out of scope for Phase 3: records are created
from supplied data. Applying a reviewer decision does update the affected
memories, their history, the audit trail and (for REPLACE) the supersession
relationship, mirroring the approved Phase 2 semantics.
"""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from typing import Any

from pymongo.database import Database as MongoDatabase

from app.database.collections import MEMORY_CONFLICTS
from app.models.conflict import (
    ConflictAction,
    ConflictDecision,
    ConflictStatus,
)
from app.models.event import EventType
from app.models.memory import HistoryChangeType, MemoryStatus
from app.schemas.conflict import ConflictCreate, ConflictUpdate
from app.services.event_service import EventService
from app.services.history_service import HistoryService
from app.services.memory_service import MemoryService
from app.services.relation_service import RelationService
from app.utils.exceptions import (
    DuplicateResourceError,
    InvalidStateError,
    NotFoundError,
)
from app.utils.object_id import new_id, utcnow
from app.utils.pagination import Pagination
from app.utils.serializers import strip_object_id

TERMINAL_STATUSES = {ConflictStatus.RESOLVED.value, ConflictStatus.REJECTED.value}


def _day_start(value: date) -> datetime:
    return datetime.combine(value, time.min, tzinfo=timezone.utc)


def _day_end(value: date) -> datetime:
    return datetime.combine(value, time.max, tzinfo=timezone.utc)


class ConflictService:
    def __init__(
        self,
        database: MongoDatabase,
        memories: MemoryService,
        history: HistoryService,
        events: EventService,
        relations: RelationService,
    ) -> None:
        self.collection = database[MEMORY_CONFLICTS]
        self.memories = memories
        self.history = history
        self.events = events
        self.relations = relations

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def present(document: dict[str, Any]) -> dict[str, Any]:
        """Expose ``detected_at`` alongside the stored ``created_at``."""
        presented = dict(document)
        presented["detected_at"] = document.get("created_at")
        return presented

    def _apply_memory(
        self,
        memory_id: str,
        changes: dict[str, Any],
        *,
        change_type: HistoryChangeType,
        reason: str,
        now: datetime,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        before = self.memories.get(memory_id)
        self.memories.collection.update_one(
            {"memory_id": memory_id}, {"$set": {**changes, "updated_at": now}}
        )
        after = self.memories.get(memory_id)
        self.history.record(
            memory_id,
            change_type,
            previous_data=before,
            updated_data=after,
            reason=reason,
            changed_at=now,
        )
        return before, after

    # ------------------------------------------------------------------ commands
    def create(self, payload: ConflictCreate) -> dict[str, Any]:
        old_memory = self.memories.get(payload.old_memory_id)
        new_memory = self.memories.get(payload.new_memory_id)

        duplicate = self.collection.find_one(
            {
                "old_memory_id": payload.old_memory_id,
                "new_memory_id": payload.new_memory_id,
                "status": {"$in": [ConflictStatus.PENDING.value, ConflictStatus.DISPUTED.value]},
            },
            {"conflict_id": 1},
        )
        if duplicate:
            raise DuplicateResourceError(
                "An open conflict already exists for these memories",
                code="CONFLICT_EXISTS",
            )

        now = utcnow()
        document = {
            "conflict_id": new_id("cf"),
            "old_memory_id": payload.old_memory_id,
            "new_memory_id": payload.new_memory_id,
            "conflict_type": payload.conflict_type.value,
            "explanation": payload.explanation,
            "suggested_action": payload.suggested_action.value
            if payload.suggested_action
            else None,
            "status": ConflictStatus.PENDING.value,
            "confidence": payload.confidence,
            "resolution": None,
            "reviewed_by": None,
            "note": None,
            "created_at": now,
            "resolved_at": None,
        }
        self.collection.insert_one(document)
        self.events.record(
            payload.new_memory_id,
            EventType.CONFLICT_DETECTED,
            payload.explanation,
            previous_value=old_memory.get("value"),
            new_value=new_memory.get("value"),
            source="Conflict review",
            timestamp=now,
        )
        return self.present(strip_object_id(document))

    def update(self, conflict_id: str, payload: ConflictUpdate) -> tuple[dict, str, list[str]]:
        conflict = self.get(conflict_id)
        if conflict["status"] in TERMINAL_STATUSES:
            raise InvalidStateError(
                "This conflict is already closed and cannot be changed",
                code="CONFLICT_STATE_INVALID",
            )

        now = utcnow()
        old = self.memories.get(conflict["old_memory_id"])
        new = self.memories.get(conflict["new_memory_id"])
        affected = [old["memory_id"], new["memory_id"]]
        resolution: str | None = None
        resolved_at: datetime | None = None
        status = ConflictStatus.RESOLVED
        message = ""

        if payload.action is ConflictDecision.DISPUTE:
            status = ConflictStatus.DISPUTED
            self._apply_memory(
                new["memory_id"],
                {"status": MemoryStatus.DISPUTED.value},
                change_type=HistoryChangeType.CONFLICT_RESOLUTION,
                reason="Reviewer marked the conflict as disputed.",
                now=now,
            )
            message = (
                "Marked as disputed. Both values stay visible and neither is used "
                "as a settled fact."
            )

        elif payload.action is ConflictDecision.REJECT:
            status = ConflictStatus.REJECTED
            resolution = ConflictAction.REJECT.value
            resolved_at = now
            self._apply_memory(
                new["memory_id"],
                {"status": MemoryStatus.ARCHIVED.value, "valid_to": now},
                change_type=HistoryChangeType.ARCHIVED,
                reason="Reviewer rejected the incoming assertion.",
                now=now,
            )
            self.events.record(
                new["memory_id"],
                EventType.ARCHIVED,
                "Reviewer rejected the incoming assertion; the existing memory was left untouched.",
                previous_value=new.get("value"),
                source="Conflict review",
                timestamp=now,
            )
            message = (
                "Rejected the incoming information. It is retained for audit and "
                "excluded from retrieval."
            )

        elif payload.resolution is ConflictAction.REPLACE:
            resolution = ConflictAction.REPLACE.value
            resolved_at = now
            old_before, old_after = self._apply_memory(
                old["memory_id"],
                {
                    "status": MemoryStatus.HISTORICAL.value,
                    "valid_to": now,
                },
                change_type=HistoryChangeType.REPLACED,
                reason="Reviewer accepted the incoming update; the previous interval was closed.",
                now=now,
            )
            new_before, new_after = self._apply_memory(
                new["memory_id"],
                {
                    "status": MemoryStatus.CURRENT.value,
                    "valid_from": new.get("valid_from") or now,
                    "valid_to": None,
                },
                change_type=HistoryChangeType.CONFLICT_RESOLUTION,
                reason="Reviewer accepted this assertion as current.",
                now=now,
            )
            self.relations.ensure(
                new["memory_id"], old["memory_id"], "SUPERSEDES"
            )
            self.events.record(
                old["memory_id"],
                EventType.REPLACED,
                "Reviewer accepted the incoming update; the previous value was closed and retained.",
                previous_value=old_before.get("value"),
                new_value=new_after.get("value"),
                source="Conflict review",
                timestamp=now,
            )
            self.events.record(
                new["memory_id"],
                EventType.CONFLICT_RESOLVED,
                "Resolution REPLACE applied from the conflict review.",
                previous_value=old_after.get("value"),
                new_value=new_after.get("value"),
                source="Conflict review",
                timestamp=now,
            )
            message = (
                f"Accepted update. “{new_after.get('value')}” is current; "
                f"“{old_before.get('value')}” is kept as history."
            )

        elif payload.resolution is ConflictAction.COEXIST:
            resolution = ConflictAction.COEXIST.value
            resolved_at = now
            new_before, new_after = self._apply_memory(
                new["memory_id"],
                {
                    "status": MemoryStatus.CURRENT.value,
                    "valid_from": new.get("valid_from") or now,
                    "valid_to": None,
                },
                change_type=HistoryChangeType.CONFLICT_RESOLUTION,
                reason="Reviewer kept both assertions as current.",
                now=now,
            )
            self.events.record(
                new["memory_id"],
                EventType.CONFLICT_RESOLVED,
                "Resolution COEXIST applied; both values remain valid.",
                previous_value=old.get("value"),
                new_value=new_after.get("value"),
                source="Conflict review",
                timestamp=now,
            )
            message = (
                "Kept both memories. They remain visible as separate current "
                "assertions."
            )

        elif payload.resolution is ConflictAction.MODIFY:
            resolution = ConflictAction.MODIFY.value
            resolved_at = now
            self._apply_memory(
                old["memory_id"],
                {
                    "value": new.get("value"),
                    "context": new.get("context") or old.get("context"),
                    "confidence": max(
                        float(old.get("confidence", 0)), float(new.get("confidence", 0))
                    ),
                },
                change_type=HistoryChangeType.UPDATED,
                reason="Reviewer amended the existing memory instead of duplicating it.",
                now=now,
            )
            self._apply_memory(
                new["memory_id"],
                {"status": MemoryStatus.ARCHIVED.value, "valid_to": now},
                change_type=HistoryChangeType.ARCHIVED,
                reason="Incoming duplicate archived after MODIFY was applied.",
                now=now,
            )
            self.events.record(
                old["memory_id"],
                EventType.UPDATED,
                "Reviewer applied MODIFY: the existing memory was amended instead of duplicated.",
                previous_value=old.get("value"),
                new_value=new.get("value"),
                source="Conflict review",
                timestamp=now,
            )
            self.events.record(
                new["memory_id"],
                EventType.CONFLICT_RESOLVED,
                "Resolution MODIFY applied; the incoming duplicate is archived.",
                previous_value=new.get("value"),
                source="Conflict review",
                timestamp=now,
            )
            message = (
                f"Corrected the existing memory to “{new.get('value')}”. "
                "One version was added."
            )

        else:  # pragma: no cover - schema guarantees a resolution
            raise InvalidStateError("Unsupported conflict decision")

        updates = {
            "status": status.value,
            "resolution": resolution,
            "reviewed_by": "reviewer",
            "resolved_at": resolved_at,
            "note": payload.note,
        }
        self.collection.update_one({"conflict_id": conflict_id}, {"$set": updates})
        return self.get(conflict_id), message, affected

    # ------------------------------------------------------------------ queries
    def list(
        self,
        pagination: Pagination,
        *,
        status: str | None = None,
        conflict_type: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if status:
            query["status"] = status
        if conflict_type:
            query["conflict_type"] = conflict_type
        if date_from or date_to:
            window: dict[str, datetime] = {}
            if date_from:
                window["$gte"] = _day_start(date_from)
            if date_to:
                window["$lte"] = _day_end(date_to)
            query["created_at"] = window

        total = self.collection.count_documents(query)
        cursor = (
            self.collection.find(query)
            .sort("created_at", -1)
            .skip(pagination.skip)
            .limit(pagination.limit)
        )
        return [self.present(strip_object_id(document)) for document in cursor], total

    def all(self) -> list[dict[str, Any]]:
        return [
            self.present(strip_object_id(document))
            for document in self.collection.find({}).sort("created_at", -1)
        ]

    def get(self, conflict_id: str) -> dict[str, Any]:
        document = self.collection.find_one({"conflict_id": conflict_id})
        if document is None:
            raise NotFoundError(
                f"Conflict '{conflict_id}' was not found",
                code="CONFLICT_NOT_FOUND",
            )
        return self.present(strip_object_id(document))

    def stats(self) -> dict[str, int]:
        counts = {
            status.value: self.collection.count_documents({"status": status.value})
            for status in ConflictStatus
        }
        total = self.collection.count_documents({})
        return {
            "total": total,
            "pending": counts["pending"],
            "resolved": counts["resolved"],
            "disputed": counts["disputed"],
            "rejected": counts["rejected"],
        }
