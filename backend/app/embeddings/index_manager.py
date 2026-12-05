"""In-process embedding index with a short-lived cache.

For the MVP data set a NumPy matrix is sufficient. The class is deliberately
small so a FAISS/vector-database implementation can replace it later without
changing the retrieval pipeline (it only exposes ids + a matrix).
"""

from __future__ import annotations

import logging
import time
from typing import Any

import numpy as np
from pymongo.database import Database as MongoDatabase

from app.database.collections import MEMORY_EMBEDDINGS
from app.embeddings.similarity import is_valid_vector, normalize

logger = logging.getLogger(__name__)

DEFAULT_TTL_SECONDS = 30.0
MAX_INDEX_RECORDS = 5000


class EmbeddingIndexManager:
    def __init__(
        self,
        database: MongoDatabase,
        *,
        ttl_seconds: float = DEFAULT_TTL_SECONDS,
    ) -> None:
        self.collection = database[MEMORY_EMBEDDINGS]
        self.ttl_seconds = ttl_seconds
        self._ids: list[str] = []
        self._matrix: np.ndarray | None = None
        self._dimension: int | None = None
        self._loaded_at = 0.0
        self._skipped = 0

    @property
    def dimension(self) -> int | None:
        return self._dimension

    def invalidate(self) -> None:
        self._loaded_at = 0.0
        self._matrix = None
        self._ids = []

    def load(self, *, force: bool = False) -> tuple[list[str], np.ndarray]:
        """Return ``(memory_ids, normalised_matrix)`` from the cache or MongoDB."""
        fresh = (
            self._matrix is not None
            and (time.monotonic() - self._loaded_at) < self.ttl_seconds
        )
        if fresh and not force:
            return self._ids, self._matrix  # type: ignore[return-value]

        cursor = (
            self.collection.find(
                {},
                {"memory_id": 1, "embedding": 1, "embedding_dimension": 1},
            )
            .sort("updated_at", -1)
            .limit(MAX_INDEX_RECORDS)
        )

        ids: list[str] = []
        vectors: list[np.ndarray] = []
        skipped = 0
        dimension: int | None = None

        for document in cursor:
            memory_id = document.get("memory_id")
            raw = document.get("embedding")
            if not memory_id or not isinstance(raw, list):
                skipped += 1
                continue
            vector = np.asarray(raw, dtype=np.float32)
            if not is_valid_vector(vector):
                skipped += 1
                continue
            if dimension is None:
                dimension = int(vector.shape[0])
            elif vector.shape[0] != dimension:
                skipped += 1
                continue
            ids.append(str(memory_id))
            vectors.append(normalize(vector))

        matrix = (
            np.vstack(vectors).astype(np.float32)
            if vectors
            else np.zeros((0, dimension or 0), dtype=np.float32)
        )
        self._ids = ids
        self._matrix = matrix
        self._dimension = dimension
        self._skipped = skipped
        self._loaded_at = time.monotonic()
        if skipped:
            logger.warning("Skipped %s invalid embedding record(s) while loading index", skipped)
        logger.debug("Loaded %s embeddings into the in-memory index", len(ids))
        return self._ids, self._matrix

    def stats(self) -> dict[str, Any]:
        ids, matrix = self.load()
        return {
            "indexed": len(ids),
            "dimension": matrix.shape[1] if matrix.size else self._dimension,
            "skipped": self._skipped,
            "cached": (time.monotonic() - self._loaded_at) < self.ttl_seconds,
        }
