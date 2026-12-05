"""Embedding generation, persistence and lifecycle helpers.

Embeddings live in their own ``memory_embeddings`` collection. One record per
memory; the content hash makes regeneration idempotent so unchanged memories are
never re-embedded.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Iterable, Mapping

import numpy as np
from pymongo.database import Database as MongoDatabase
from pymongo.errors import PyMongoError

from app.config import Settings, get_settings
from app.database.collections import MEMORIES, MEMORY_EMBEDDINGS
from app.embeddings.model import (
    EmbeddingModel,
    EmbeddingModelUnavailable,
    get_embedding_model,
)
from app.embeddings.text_builder import TEXT_VERSION, build_memory_text, content_hash
from app.utils.exceptions import NotFoundError
from app.utils.object_id import utcnow

logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(
        self,
        database: MongoDatabase,
        *,
        model: EmbeddingModel | Any | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.database = database
        self.memories = database[MEMORIES]
        self.collection = database[MEMORY_EMBEDDINGS]
        self.settings = settings or get_settings()
        self.model: Any = model or get_embedding_model(
            self.settings.embedding_model, self.settings.embedding_device
        )

    # ------------------------------------------------------------------ model
    @property
    def model_name(self) -> str:
        return getattr(self.model, "model_name", self.settings.embedding_model)

    @property
    def dimension(self) -> int | None:
        return getattr(self.model, "dimension", None)

    def ensure_available(self) -> int:
        """Load the model and return its actual dimension."""
        self.model.load()
        if not self.dimension:
            raise EmbeddingModelUnavailable(
                "The embedding model did not report a dimension."
            )
        return int(self.dimension)

    def embed_texts(self, texts: Iterable[str]) -> np.ndarray:
        items = list(texts)
        matrix = self.model.encode(items, self.settings.embedding_batch_size)
        matrix = np.asarray(matrix, dtype=np.float32)
        if matrix.ndim != 2:
            raise EmbeddingModelUnavailable("Embedding output was not a matrix.")
        if matrix.shape[0] != len(items):
            raise EmbeddingModelUnavailable("Embedding output row count mismatch.")
        if matrix.size and not np.all(np.isfinite(matrix)):
            raise EmbeddingModelUnavailable("Embedding output contained invalid values.")
        return matrix

    def embed_query(self, query: str) -> np.ndarray:
        matrix = self.embed_texts([query])
        if matrix.shape[0] != 1 or matrix.shape[1] == 0:
            raise EmbeddingModelUnavailable("Could not embed the query.")
        return matrix[0]

    # ----------------------------------------------------------------- records
    def get_record(self, memory_id: str) -> dict[str, Any] | None:
        document = self.collection.find_one({"memory_id": memory_id})
        return {key: value for key, value in document.items() if key != "_id"} if document else None

    def all_records(self) -> dict[str, dict[str, Any]]:
        return {
            str(document["memory_id"]): document
            for document in self.collection.find({})
            if document.get("memory_id")
        }

    def delete_for_memory(self, memory_id: str) -> int:
        return int(self.collection.delete_one({"memory_id": memory_id}).deleted_count)

    def generate_for_memory(
        self,
        memory: Mapping[str, Any],
        *,
        force: bool = False,
    ) -> dict[str, Any]:
        """Create or refresh the embedding for one memory document.

        Returns ``{"status": "created"|"updated"|"unchanged", "record": ...}``.
        Raises :class:`EmbeddingModelUnavailable` on model failure so callers can
        report it rather than writing an inconsistent record.
        """
        memory_id = str(memory["memory_id"])
        text = build_memory_text(memory)
        digest = content_hash(text)
        existing = self.get_record(memory_id)

        if (
            not force
            and existing
            and existing.get("content_hash") == digest
            and existing.get("model_name") == self.model_name
            and existing.get("embedding_dimension")
        ):
            return {"status": "unchanged", "record": existing}

        matrix = self.embed_texts([text])
        vector = matrix[0]
        dimension = int(vector.shape[0])
        if dimension <= 0:
            raise EmbeddingModelUnavailable("The generated embedding was empty.")

        now = utcnow()
        record = {
            "memory_id": memory_id,
            "embedding": [float(value) for value in vector],
            "model_name": self.model_name,
            "embedding_dimension": dimension,
            "content_hash": digest,
            "text_version": TEXT_VERSION,
            "created_at": (existing or {}).get("created_at") or now,
            "updated_at": now,
        }
        self.collection.update_one(
            {"memory_id": memory_id}, {"$set": record}, upsert=True
        )
        status = "updated" if existing else "created"
        logger.info("Embedding %s for memory %s (%s dims)", status, memory_id, dimension)
        return {"status": status, "record": record}

    def regenerate(self, memory_id: str) -> dict[str, Any]:
        document = self.memories.find_one({"memory_id": memory_id})
        if document is None:
            raise NotFoundError(
                f"Memory '{memory_id}' was not found", code="MEMORY_NOT_FOUND"
            )
        return self.generate_for_memory(document, force=True)

    # ------------------------------------------------------------------- admin
    def status(self) -> dict[str, Any]:
        memories = list(
            self.memories.find(
                {}, {"memory_id": 1, "subject": 1, "category": 1, "attribute": 1,
                     "value": 1, "context": 1}
            ).limit(10000)
        )
        records = self.all_records()

        embedded = 0
        stale = 0
        missing = 0
        dimension: int | None = None
        for memory in memories:
            memory_id = memory.get("memory_id")
            if not memory_id:
                continue
            record = records.get(str(memory_id))
            if record is None:
                missing += 1
                continue
            embedded += 1
            if dimension is None and record.get("embedding_dimension"):
                dimension = int(record["embedding_dimension"])
            digest = content_hash(build_memory_text(memory))
            if (
                record.get("content_hash") != digest
                or record.get("model_name") != self.model_name
            ):
                stale += 1

        model_status = (
            self.model.status()
            if hasattr(self.model, "status")
            else {"model_name": self.model_name, "dimension": dimension}
        )
        return {
            "model_name": self.model_name,
            "embedding_dimension": dimension or model_status.get("dimension"),
            "device": self.settings.embedding_device,
            "memories_total": len(memories),
            "memories_embedded": embedded,
            "memories_missing": missing,
            "memories_stale": stale,
            "orphaned_records": max(0, len(records) - embedded),
            "model": model_status,
        }

    def backfill(
        self,
        *,
        force: bool = False,
        limit: int = 500,
        only_missing: bool = False,
    ) -> dict[str, Any]:
        """Embed stored memories in bounded batches.

        Failures are collected per memory; the rest of the batch still runs.
        Raises only when the model itself cannot be loaded.
        """
        self.ensure_available()
        query: dict[str, Any] = {}
        if only_missing:
            embedded_ids = list(self.collection.distinct("memory_id"))
            query["memory_id"] = {"$nin": embedded_ids}

        summary: dict[str, Any] = {
            "processed": 0,
            "created": 0,
            "updated": 0,
            "unchanged": 0,
            "failed": 0,
            "errors": [],
            "model_name": self.model_name,
            "embedding_dimension": self.dimension,
        }
        cursor = self.memories.find(query).sort("updated_at", -1).limit(max(1, min(limit, 2000)))
        for document in cursor:
            summary["processed"] += 1
            try:
                result = self.generate_for_memory(document, force=force)
            except (EmbeddingModelUnavailable, PyMongoError, ValueError) as exc:
                summary["failed"] += 1
                if len(summary["errors"]) < 10:
                    summary["errors"].append(
                        {
                            "memory_id": document.get("memory_id"),
                            "error": f"{type(exc).__name__}: {exc}",
                        }
                    )
                logger.warning(
                    "Embedding backfill failed for %s: %s",
                    document.get("memory_id"),
                    exc,
                )
                continue
            summary[result["status"]] = summary.get(result["status"], 0) + 1
        return summary


def validity_now(moment: datetime | None = None) -> datetime:
    return moment or utcnow()
