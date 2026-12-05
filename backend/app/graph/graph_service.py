"""Related memories for a selected memory.

Stored relationships come first and are labelled with their Phase 5 type.
Semantic suggestions are appended only above the configured threshold and are
explicitly marked ``suggested``; they are never persisted as contradictions.
"""

from __future__ import annotations

from typing import Any

from pymongo.database import Database as MongoDatabase

from app.config import Settings, get_settings
from app.database.collections import MEMORIES, MEMORY_EMBEDDINGS, MEMORY_RELATIONS
from app.embeddings.embedding_service import EmbeddingService
from app.graph.graph_builder import semantic_relations
from app.utils.exceptions import NotFoundError
from app.utils.serializers import strip_object_id


class RelatedMemoryService:
    def __init__(
        self,
        database: MongoDatabase,
        *,
        embeddings: EmbeddingService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.memories = database[MEMORIES]
        self.relations = database[MEMORY_RELATIONS]
        self.embedding_records = database[MEMORY_EMBEDDINGS]
        self.embeddings = embeddings or EmbeddingService(database)
        self.settings = settings or get_settings()

    def _memory_map(self) -> dict[str, dict[str, Any]]:
        return {
            str(document["memory_id"]): strip_object_id(document)
            for document in self.memories.find({})
            if document.get("memory_id")
        }

    def _records(self) -> dict[str, dict[str, Any]]:
        return {
            str(document["memory_id"]): document
            for document in self.embedding_records.find({})
            if document.get("memory_id")
        }

    def related(
        self,
        memory_id: str,
        *,
        limit: int = 10,
        threshold: float | None = None,
        include_semantic: bool = True,
    ) -> dict[str, Any]:
        memory = self.memories.find_one({"memory_id": memory_id})
        if memory is None:
            raise NotFoundError(
                f"Memory '{memory_id}' was not found", code="MEMORY_NOT_FOUND"
            )
        memories = self._memory_map()

        related: list[dict[str, Any]] = []
        linked_ids: set[str] = set()
        for relation in self.relations.find(
            {"$or": [{"source_memory_id": memory_id}, {"target_memory_id": memory_id}]}
        ):
            other_id = (
                relation.get("target_memory_id")
                if relation.get("source_memory_id") == memory_id
                else relation.get("source_memory_id")
            )
            if not other_id or other_id == memory_id or other_id in linked_ids:
                continue
            other = memories.get(other_id)
            if other is None or other.get("status") == "archived":
                continue
            linked_ids.add(other_id)
            related.append(
                {
                    "memory_id": other_id,
                    "subject": other.get("subject"),
                    "attribute": other.get("attribute"),
                    "value": other.get("value"),
                    "category": other.get("category"),
                    "status": other.get("status"),
                    "confidence": other.get("confidence"),
                    "valid_from": other.get("valid_from"),
                    "valid_to": other.get("valid_to"),
                    "relation_type": relation.get("relation_type", "RELATED_TO"),
                    "suggested": False,
                    "similarity_score": None,
                }
            )

        resolved_threshold = (
            threshold if threshold is not None else self.settings.graph_semantic_threshold
        )
        if include_semantic:
            existing_pairs = {
                frozenset(
                    (relation.get("source_memory_id"), relation.get("target_memory_id"))
                )
                for relation in self.relations.find({})
                if relation.get("source_memory_id") and relation.get("target_memory_id")
            }
            focus = [memories[memory_id]] if memory_id in memories else []
            for suggestion in semantic_relations(
                focus,
                self._records(),
                threshold=resolved_threshold,
                max_edges=max(1, limit),
                existing_pairs=existing_pairs,
                focus_memory_id=memory_id,
            ):
                other_id = (
                    suggestion["target_memory_id"]
                    if suggestion["source_memory_id"] == memory_id
                    else suggestion["source_memory_id"]
                )
                if other_id in linked_ids:
                    continue
                other = memories.get(other_id)
                if other is None:
                    continue
                linked_ids.add(other_id)
                related.append(
                    {
                        "memory_id": other_id,
                        "subject": other.get("subject"),
                        "attribute": other.get("attribute"),
                        "value": other.get("value"),
                        "category": other.get("category"),
                        "status": other.get("status"),
                        "confidence": other.get("confidence"),
                        "valid_from": other.get("valid_from"),
                        "valid_to": other.get("valid_to"),
                        "relation_type": "RELATED_TO",
                        "suggested": True,
                        "similarity_score": suggestion["similarity_score"],
                    }
                )

        related.sort(
            key=lambda item: (
                item["suggested"],
                -(item.get("similarity_score") or 0),
                str(item.get("value") or ""),
            )
        )
        return {
            "memory_id": memory_id,
            "related": related[:limit],
            "total": min(len(related), limit),
            "threshold": resolved_threshold,
            "semantic_enabled": include_semantic,
        }
