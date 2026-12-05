"""Build a bounded, provenance-preserving evidence package for answers."""

from __future__ import annotations

from typing import Any, Mapping

from pymongo.database import Database as MongoDatabase

from app.database.collections import MEMORY_SOURCES
from app.retrieval.reranker import RankedMemory
from app.retrieval.temporal_filter import validity_payload


class ContextBuilder:
    def __init__(self, database: MongoDatabase, limit: int = 6) -> None:
        self.sources = database[MEMORY_SOURCES]
        self.limit = max(1, limit)

    def _source(self, memory: Mapping[str, Any]) -> dict[str, Any]:
        memory_id = memory.get("memory_id")
        document = None
        if memory_id:
            document = self.sources.find_one({"memory_id": memory_id})
        if document is None and memory_id:
            document = self.sources.find_one({"source_reference": memory_id})
        if document is None:
            return {
                "source": memory.get("source"),
                "source_id": memory.get("source_id"),
                "source_type": memory.get("source"),
                "reference": None,
                "source_text": None,
            }
        return {
            "source": memory.get("source") or document.get("source_type"),
            "source_id": document.get("source_id") or memory.get("source_id"),
            "source_type": document.get("source_type"),
            "reference": document.get("source_reference"),
            "source_text": document.get("source_text"),
        }

    @staticmethod
    def item(ranked: RankedMemory, source: Mapping[str, Any]) -> dict[str, Any]:
        memory = ranked.memory
        return {
            "memory_id": memory.get("memory_id"),
            "subject": memory.get("subject"),
            "category": memory.get("category"),
            "attribute": memory.get("attribute"),
            "value": memory.get("value"),
            "context": memory.get("context") or "",
            "status": memory.get("status"),
            "confidence": memory.get("confidence"),
            "validity": validity_payload(memory),
            "source": dict(source),
            "similarity_score": ranked.similarity,
            "ranking_score": ranked.ranking_score,
            "factors": ranked.factors,
        }

    def build(self, ranked: list[RankedMemory]) -> dict[str, Any]:
        selected = ranked[: self.limit]
        items = [self.item(item, self._source(item.memory)) for item in selected]
        lines = []
        for item in items:
            validity = item["validity"]
            period = (
                f"{validity.get('valid_from') or 'unknown'} → "
                f"{validity.get('valid_to') or 'present'}"
            )
            lines.append(
                f"- [{item['memory_id']}] {item['category']} · "
                f"{item['attribute']}: {item['value']} "
                f"(status: {item['status']}, validity: {period}, "
                f"source: {item['source'].get('source') or 'unknown'})"
            )
        return {
            "items": items,
            "memory_ids": [item["memory_id"] for item in items],
            "text": "\n".join(lines),
        }
