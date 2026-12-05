"""NumPy cosine similarity helpers.

Embeddings are already L2-normalised when generated; every function here
re-normalises defensively so a zero or invalid vector can never produce a
misleading score. Similarity is a relevance signal only, never proof that two
memories contradict each other.
"""

from __future__ import annotations

import logging

import numpy as np

logger = logging.getLogger(__name__)


def normalize(vector: np.ndarray) -> np.ndarray:
    """L2-normalise a 1-D vector. Zero vectors are returned unchanged."""
    array = np.asarray(vector, dtype=np.float32).reshape(-1)
    norm = float(np.linalg.norm(array))
    if not np.isfinite(norm) or norm <= 0.0:
        return np.zeros_like(array)
    return array / norm


def is_valid_vector(vector: np.ndarray) -> bool:
    array = np.asarray(vector, dtype=np.float32)
    return (
        array.ndim == 1
        and array.size > 0
        and bool(np.all(np.isfinite(array)))
        and float(np.linalg.norm(array)) > 0.0
    )


def cosine_similarity(query: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """Cosine similarity between one query and every row of ``matrix``.

    Invalid rows score ``-1`` so callers can filter rather than rank them.
    A dimension mismatch raises ``ValueError``; retrieval handles it per memory.
    """
    query_vector = normalize(query)
    if query_vector.size == 0:
        return np.zeros((0,), dtype=np.float32)

    rows = np.asarray(matrix, dtype=np.float32)
    if rows.ndim == 1:
        rows = rows.reshape(1, -1)
    if rows.ndim != 2:
        raise ValueError("The embedding matrix must be two-dimensional.")
    if rows.shape[0] == 0:
        return np.zeros((0,), dtype=np.float32)
    if rows.shape[1] != query_vector.size:
        raise ValueError(
            f"Dimension mismatch: query has {query_vector.size}, "
            f"index has {rows.shape[1]}."
        )

    norms = np.linalg.norm(rows, axis=1)
    valid = np.isfinite(norms) & (norms > 0)
    scores = np.full(rows.shape[0], -1.0, dtype=np.float32)
    if np.any(valid):
        scores[valid] = (rows[valid] @ query_vector) / norms[valid]
    scores = np.clip(scores, -1.0, 1.0)
    scores[~np.isfinite(scores)] = -1.0
    return scores


def top_indices(scores: np.ndarray, limit: int) -> list[int]:
    """Indices of the highest scores, stable for equal values."""
    if scores.size == 0 or limit <= 0:
        return []
    order = np.argsort(-scores, kind="stable")[: min(limit, scores.size)]
    return [int(index) for index in order]
