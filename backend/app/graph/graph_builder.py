"""Graph construction and semantic edge suggestions.

Phase 5 stored relationships remain authoritative. Similarity may only suggest
``RELATED_TO`` edges: it never creates ``CONTRADICTS`` or ``SUPERSEDES``.
"""

from __future__ import annotations

import logging
from typing import Any, Iterable, Mapping

import networkx as nx
import numpy as np

logger = logging.getLogger(__name__)


def build_network_graph(
    memories: Iterable[Mapping[str, Any]],
    relations: Iterable[Mapping[str, Any]],
) -> nx.MultiDiGraph:
    """Nodes are memories; stored relationships are the only authoritative edges."""
    graph = nx.MultiDiGraph()
    for memory in memories:
        graph.add_node(
            memory["memory_id"],
            subject=memory.get("subject"),
            category=memory.get("category"),
            status=memory.get("status"),
        )
    for relation in relations:
        source = relation.get("source_memory_id")
        target = relation.get("target_memory_id")
        if not source or not target or source == target:
            continue
        if source not in graph or target not in graph:
            continue
        graph.add_edge(
            source,
            target,
            key=relation.get("relation_id"),
            relation_type=relation.get("relation_type", "RELATED_TO"),
        )
    return graph


def semantic_relations(
    memories: Iterable[Mapping[str, Any]],
    records: Mapping[str, Mapping[str, Any]],
    *,
    threshold: float = 0.55,
    max_edges: int = 60,
    existing_pairs: set[frozenset[str]] | None = None,
    focus_memory_id: str | None = None,
) -> list[dict[str, Any]]:
    """Suggest RELATED_TO pairs whose cosine similarity meets ``threshold``.

    Duplicate and self pairs are skipped. Existing stored relationships are
    excluded so Phase 5 data stays authoritative and edges are not doubled.
    """
    existing = existing_pairs or set()
    ids: list[str] = []
    vectors: list[np.ndarray] = []
    dimension: int | None = None

    for memory in memories:
        memory_id = memory.get("memory_id")
        if not memory_id or memory.get("status") == "archived":
            continue
        record = records.get(str(memory_id))
        raw = (record or {}).get("embedding")
        if not raw:
            continue
        vector = np.asarray(raw, dtype=np.float32).reshape(-1)
        if vector.size == 0 or not np.all(np.isfinite(vector)):
            continue
        norm = float(np.linalg.norm(vector))
        if norm <= 0:
            continue
        if dimension is None:
            dimension = int(vector.size)
        elif vector.size != dimension:
            continue
        ids.append(str(memory_id))
        vectors.append(vector / norm)

    if dimension is None or len(ids) < 2:
        return []

    matrix = np.vstack(vectors)
    scores = np.clip(matrix @ matrix.T, -1.0, 1.0)
    candidates: list[tuple[float, str, str]] = []
    for row in range(len(ids)):
        for column in range(row + 1, len(ids)):
            source, target = ids[row], ids[column]
            if focus_memory_id and focus_memory_id not in {source, target}:
                continue
            if frozenset((source, target)) in existing:
                continue
            score = float(scores[row, column])
            if score >= threshold:
                candidates.append((score, source, target))

    candidates.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "source_memory_id": source,
            "target_memory_id": target,
            "relation_type": "RELATED_TO",
            "similarity_score": round(score, 4),
            "suggested": True,
        }
        for score, source, target in candidates[:max_edges]
    ]
