"""Best-effort embedding synchronization for memory lifecycle hooks.

Memory writes must never fail because the local model is unavailable. Hooks log
the failure, leave the memory intact and report the gap through
``/api/embeddings/status``; ``/api/embeddings/backfill`` retries.
"""

from __future__ import annotations

import logging
from typing import Any, Mapping

from pymongo.database import Database as MongoDatabase

from app.embeddings.embedding_service import EmbeddingService
from app.embeddings.model import EmbeddingModelUnavailable

logger = logging.getLogger(__name__)

#: Fields whose change requires a fresh embedding.
EMBEDDING_FIELDS: tuple[str, ...] = (
    "subject",
    "attribute",
    "value",
    "category",
    "context",
)


def embedding_content_changed(before: Mapping[str, Any], after: Mapping[str, Any]) -> bool:
    return any(before.get(field) != after.get(field) for field in EMBEDDING_FIELDS)


class EmbeddingSyncService:
    def __init__(
        self,
        database: MongoDatabase,
        embeddings: EmbeddingService | None = None,
    ) -> None:
        self.database = database
        self.embeddings = embeddings or EmbeddingService(database)

    def sync_memory(
        self,
        memory: Mapping[str, Any],
        *,
        force: bool = False,
    ) -> dict[str, Any] | None:
        """Generate or refresh one memory's embedding. Never raises."""
        if not self.embeddings.settings.embedding_enabled:
            return None
        try:
            return self.embeddings.generate_for_memory(memory, force=force)
        except Exception as exc:  # noqa: BLE001 - memory writes must not fail
            logger.warning(
                "Embedding sync skipped for memory %s: %s: %s",
                memory.get("memory_id"),
                type(exc).__name__,
                exc,
            )
            return None

    def remove_memory(self, memory_id: str) -> None:
        try:
            self.embeddings.delete_for_memory(memory_id)
        except Exception:  # noqa: BLE001 - cleanup must not break the request
            logger.exception("Could not remove embedding for memory %s", memory_id)

    def backfill(self, *, force: bool = False, limit: int = 500) -> dict[str, Any]:
        return self.embeddings.backfill(force=force, limit=limit)
