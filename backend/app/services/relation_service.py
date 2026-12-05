"""Explicit memory relationships.

Only relationships supplied by a client are stored here. Phase 3 does not infer
edges from text.
"""

from __future__ import annotations

from typing import Any

from pymongo.database import Database as MongoDatabase
from pymongo.errors import DuplicateKeyError

from app.database.collections import MEMORIES, MEMORY_RELATIONS
from app.schemas.relation import RelationCreate
from app.utils.exceptions import (
    DuplicateResourceError,
    NotFoundError,
    ValidationAppError,
)
from app.utils.object_id import new_id, utcnow
from app.utils.pagination import Page, Pagination
from app.utils.serializers import strip_object_id


class RelationService:
    def __init__(self, database: MongoDatabase) -> None:
        self.database = database
        self.collection = database[MEMORY_RELATIONS]
        self.memories = database[MEMORIES]

    # ------------------------------------------------------------------ helpers
    def _ensure_memory(self, memory_id: str) -> None:
        if self.memories.find_one({"memory_id": memory_id}, {"_id": 1}) is None:
            raise NotFoundError(
                f"Memory '{memory_id}' was not found", code="MEMORY_NOT_FOUND"
            )

    def exists(self, source_id: str, target_id: str, relation_type: str) -> bool:
        return (
            self.collection.find_one(
                {
                    "source_memory_id": source_id,
                    "target_memory_id": target_id,
                    "relation_type": relation_type,
                },
                {"_id": 1},
            )
            is not None
        )

    # ------------------------------------------------------------------ commands
    def create(self, payload: RelationCreate) -> dict[str, Any]:
        if payload.source_memory_id == payload.target_memory_id:
            raise ValidationAppError(
                "A memory cannot have a relationship with itself",
                code="SELF_RELATION",
            )

        self._ensure_memory(payload.source_memory_id)
        self._ensure_memory(payload.target_memory_id)

        relation_type = payload.relation_type.value
        if self.exists(
            payload.source_memory_id, payload.target_memory_id, relation_type
        ):
            raise DuplicateResourceError(
                "This relationship already exists", code="RELATION_EXISTS"
            )

        document = {
            "relation_id": new_id("rel"),
            "source_memory_id": payload.source_memory_id,
            "target_memory_id": payload.target_memory_id,
            "relation_type": relation_type,
            "created_at": utcnow(),
        }
        try:
            self.collection.insert_one(document)
        except DuplicateKeyError as exc:  # pragma: no cover - unique index race
            raise DuplicateResourceError(
                "This relationship already exists", code="RELATION_EXISTS"
            ) from exc
        return strip_object_id(document)

    def ensure(
        self, source_id: str, target_id: str, relation_type: str
    ) -> dict[str, Any]:
        """Idempotently create a relationship used by conflict resolution."""
        existing = self.collection.find_one(
            {
                "source_memory_id": source_id,
                "target_memory_id": target_id,
                "relation_type": relation_type,
            }
        )
        if existing:
            return strip_object_id(existing)
        document = {
            "relation_id": new_id("rel"),
            "source_memory_id": source_id,
            "target_memory_id": target_id,
            "relation_type": relation_type,
            "created_at": utcnow(),
        }
        self.collection.insert_one(document)
        return strip_object_id(document)

    # ------------------------------------------------------------------ queries
    def list(
        self,
        pagination: Pagination,
        *,
        source_memory_id: str | None = None,
        target_memory_id: str | None = None,
        relation_type: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if source_memory_id:
            query["source_memory_id"] = source_memory_id
        if target_memory_id:
            query["target_memory_id"] = target_memory_id
        if relation_type:
            query["relation_type"] = relation_type

        total = self.collection.count_documents(query)
        cursor = (
            self.collection.find(query)
            .sort("created_at", -1)
            .skip(pagination.skip)
            .limit(pagination.limit)
        )
        return [strip_object_id(document) for document in cursor], total

    def all(self) -> list[dict[str, Any]]:
        cursor = self.collection.find({}).sort("created_at", 1)
        return [strip_object_id(document) for document in cursor]

    def get(self, relation_id: str) -> dict[str, Any]:
        document = self.collection.find_one({"relation_id": relation_id})
        if document is None:
            raise NotFoundError(
                f"Relationship '{relation_id}' was not found",
                code="RELATION_NOT_FOUND",
            )
        return strip_object_id(document)

    def delete(self, relation_id: str) -> dict[str, Any]:
        document = self.get(relation_id)
        self.collection.delete_one({"relation_id": relation_id})
        return document
