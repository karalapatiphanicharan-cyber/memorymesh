"""Cosine-similarity search over stored memory embeddings.

Filtering (category, status, temporal validity) happens before similarity is
computed so only eligible rows are scored. Similarity is relevance only; this
module never writes relationships or conflicts.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Iterable, Mapping

import numpy as np

from app.embeddings.index_manager import EmbeddingIndexManager
from app.embeddings.similarity import cosine_similarity

logger = logging.getLogger(__name__)


class EmbeddingDimensionError(ValueError):
    """The query and stored embeddings have incompatible dimensions."""


@dataclass
class SemanticCandidate:
    memory: dict[str, Any]
    similarity: float


class SemanticSearch:
    def __init__(self, index_manager: EmbeddingIndexManager) -> None:
        self.index = index_manager

    def search(
        self,
        query_vector: np.ndarray,
        memories: Mapping[str, dict[str, Any]],
        *,
        allowed_ids: Iterable[str] | None = None,
        threshold: float = 0.35,
        limit: int = 5,
    ) -> list[SemanticCandidate]:
        ids, matrix = self.index.load()
        if not ids or matrix.size == 0:
            return []

        query = np.asarray(query_vector, dtype=np.float32).reshape(-1)
        if query.size != matrix.shape[1]:
            raise EmbeddingDimensionError(
                f"Query dimension {query.size} does not match the stored "
                f"embedding dimension {matrix.shape[1]}. Re-run the backfill."
            )

        allowed = set(allowed_ids) if allowed_ids is not None else None
        rows: list[int] = []
        row_ids: list[str] = []
        for row, memory_id in enumerate(ids):
            if allowed is not None and memory_id not in allowed:
                continue
            memory = memories.get(memory_id)
            if memory is None or memory.get("status") == "archived":
                continue
            rows.append(row)
            row_ids.append(memory_id)
        if not rows:
            return []

        scores = cosine_similarity(query, matrix[rows])
        candidates = [
            SemanticCandidate(memory=memories[memory_id], similarity=float(score))
            for memory_id, score in zip(row_ids, scores)
            if score >= threshold
        ]
        candidates.sort(key=lambda item: item.similarity, reverse=True)
        return candidates[: max(1, limit)]
