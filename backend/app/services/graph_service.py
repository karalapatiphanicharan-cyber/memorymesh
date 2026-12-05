"""Memory graph projection.

Builds the React Flow payload from stored memories, relationships and open
conflicts. Layout is deterministic and mirrors the Phase 2 canvas so existing
components render without changes.
"""

from __future__ import annotations

from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database as MongoDatabase

from app.config import Settings, get_settings
from app.database.collections import (
    MEMORIES,
    MEMORY_CONFLICTS,
    MEMORY_EMBEDDINGS,
    MEMORY_RELATIONS,
)
from app.embeddings.embedding_service import EmbeddingService
from app.graph.graph_builder import semantic_relations
from app.models.conflict import ConflictStatus
from app.utils.serializers import serialize_value, strip_object_id

COLUMN_GAP = 340
ROW_GAP = 118

RELATION_LABELS = {
    "RELATED_TO": "Related",
    "SUPERSEDES": "Supersedes",
    "CONTRADICTS": "Contradicts",
    "DERIVED_FROM": "Derived from",
    "UPDATES": "Updates",
}


def _pluralize(count: int, singular: str, plural: str) -> str:
    return singular if count == 1 else plural


class GraphService:
    def __init__(
        self,
        database: MongoDatabase,
        embeddings: EmbeddingService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.memories = database[MEMORIES]
        self.relations = database[MEMORY_RELATIONS]
        self.conflicts = database[MEMORY_CONFLICTS]
        self.embedding_records = database[MEMORY_EMBEDDINGS]
        self.embeddings = embeddings
        self.settings = settings or get_settings()

    def build(
        self,
        *,
        category: str | None = None,
        status: str | None = None,
        relation_type: str | None = None,
        include_semantic: bool = False,
        semantic_threshold: float | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        query: dict[str, Any] = {}
        if category:
            query["category"] = category
        if status:
            query["status"] = status

        memories = [
            strip_object_id(document)
            for document in self.memories.find(query).sort("updated_at", DESCENDING).limit(300)
        ]
        by_id = {memory["memory_id"]: memory for memory in memories}
        relation_docs = [
            strip_object_id(document)
            for document in self.relations.find({}).sort("created_at", 1)
        ]

        positions: dict[str, dict[str, float]] = {}
        subjects = list(dict.fromkeys(memory["subject"] for memory in memories))
        for index, subject in enumerate(subjects):
            positions[f"entity_{subject}"] = {"x": 0, "y": index * 220}

        groups = {
            "current": [m for m in memories if m.get("status") == "current"],
            "historical": [m for m in memories if m.get("status") == "historical"],
            "inactive": [
                m for m in memories if m.get("status") in {"disputed", "archived"}
            ],
        }
        for index, memory in enumerate(groups["current"]):
            positions[memory["memory_id"]] = {
                "x": COLUMN_GAP + (index % 2) * 300,
                "y": (index // 2) * ROW_GAP,
            }
        for index, memory in enumerate(groups["historical"]):
            positions[memory["memory_id"]] = {
                "x": COLUMN_GAP + 2 * 300,
                "y": index * ROW_GAP,
            }
        for index, memory in enumerate(groups["inactive"]):
            positions[memory["memory_id"]] = {
                "x": COLUMN_GAP + 3 * 300,
                "y": index * ROW_GAP,
            }

        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []

        for subject in subjects:
            count = sum(1 for memory in memories if memory["subject"] == subject)
            nodes.append(
                {
                    "id": f"entity_{subject}",
                    "type": "entity",
                    "position": positions[f"entity_{subject}"],
                    "data": {
                        "kind": "entity",
                        "label": subject,
                        "attribute": "Entity",
                        "value": f"{count} {_pluralize(count, 'memory', 'memories')}",
                        "status": "entity",
                        "category": "Entity",
                        "confidence": 1,
                    },
                }
            )

        for memory in memories:
            nodes.append(
                {
                    "id": memory["memory_id"],
                    "type": "memory",
                    "position": positions[memory["memory_id"]],
                    "data": {
                        "kind": "memory",
                        "label": f"{memory['subject']} · {memory['attribute']}",
                        "attribute": memory["attribute"],
                        "value": memory["value"],
                        "status": memory["status"],
                        "category": memory["category"],
                        "confidence": memory["confidence"],
                        "memoryId": memory["memory_id"],
                        "updatedAt": serialize_value(memory["updated_at"]),
                    },
                }
            )
            edges.append(
                {
                    "id": f"link_{memory['memory_id']}",
                    "source": f"entity_{memory['subject']}",
                    "target": memory["memory_id"],
                    "type": "RELATED_TO",
                    "label": "",
                    "relation_type": "RELATED_TO",
                }
            )

        for relation in relation_docs:
            source = relation.get("source_memory_id")
            target = relation.get("target_memory_id")
            if source not in by_id or target not in by_id:
                continue
            rel_type = relation.get("relation_type", "RELATED_TO")
            edges.append(
                {
                    "id": relation["relation_id"],
                    "source": source,
                    "target": target,
                    "type": rel_type,
                    "label": RELATION_LABELS.get(rel_type, rel_type.title()),
                    "relation_type": rel_type,
                }
            )

        open_conflicts = [
            strip_object_id(document)
            for document in self.conflicts.find(
                {"status": {"$in": [ConflictStatus.PENDING.value, ConflictStatus.DISPUTED.value]}}
            ).sort("created_at", 1)
            if document.get("old_memory_id") in by_id
            and document.get("new_memory_id") in by_id
        ]
        for index, conflict in enumerate(open_conflicts):
            node_id = f"conflict_{conflict['conflict_id']}"
            nodes.append(
                {
                    "id": node_id,
                    "type": "conflict",
                    "position": {"x": COLUMN_GAP + 3 * 300, "y": 260 + index * 150},
                    "data": {
                        "kind": "conflict",
                        "label": f"Conflict · {conflict['conflict_type']}",
                        "attribute": conflict["conflict_type"],
                        "value": conflict.get("suggested_action") or "",
                        "status": conflict["status"],
                        "category": "Conflict",
                        "confidence": conflict.get("confidence", 0.5),
                        "conflictId": conflict["conflict_id"],
                    },
                }
            )
            edges.append(
                {
                    "id": f"cf_edge_old_{conflict['conflict_id']}",
                    "source": conflict["old_memory_id"],
                    "target": node_id,
                    "type": "CONTRADICTS",
                    "label": "Conflicts",
                    "relation_type": "CONTRADICTS",
                }
            )
            edges.append(
                {
                    "id": f"cf_edge_new_{conflict['conflict_id']}",
                    "source": node_id,
                    "target": conflict["new_memory_id"],
                    "type": "CONTRADICTS",
                    "label": "",
                    "relation_type": "CONTRADICTS",
                }
            )

        if include_semantic:
            records = {
                str(document["memory_id"]): document
                for document in self.embedding_records.find({})
                if document.get("memory_id")
            }
            existing_pairs = {
                frozenset(
                    (relation.get("source_memory_id"), relation.get("target_memory_id"))
                )
                for relation in relation_docs
                if relation.get("source_memory_id") and relation.get("target_memory_id")
            }
            suggestions = semantic_relations(
                memories,
                records,
                threshold=(
                    semantic_threshold
                    if semantic_threshold is not None
                    else self.settings.graph_semantic_threshold
                ),
                max_edges=self.settings.graph_semantic_max_edges,
                existing_pairs=existing_pairs,
            )
            for suggestion in suggestions:
                source = suggestion["source_memory_id"]
                target = suggestion["target_memory_id"]
                edges.append(
                    {
                        "id": f"sem_{source}_{target}",
                        "source": source,
                        "target": target,
                        "type": "RELATED_TO",
                        "label": "Semantically related",
                        "relation_type": "RELATED_TO",
                        "suggested": True,
                        "similarity_score": suggestion["similarity_score"],
                    }
                )

        if relation_type:
            edges = [edge for edge in edges if edge["relation_type"] == relation_type]

        known = {node["id"] for node in nodes}
        return {
            "nodes": nodes,
            "edges": [
                edge
                for edge in edges
                if edge["source"] in known and edge["target"] in known
            ],
        }
