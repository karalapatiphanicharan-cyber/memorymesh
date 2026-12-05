"""Graph enhancement: semantic suggestions respect stored relationships."""

from __future__ import annotations

import numpy as np

from app.graph.graph_builder import build_network_graph, semantic_relations
from app.graph.graph_service import RelatedMemoryService
from app.services.graph_service import GraphService
from tests.fakes import make_memory


def record(memory_id: str, vector: list[float]) -> dict:
    return {
        "memory_id": memory_id,
        "embedding": vector,
        "embedding_dimension": len(vector),
        "model_name": "fake-mini",
    }


def test_network_graph_contains_only_stored_edges():
    memories = [make_memory("mem_a", value="A"), make_memory("mem_b", value="B")]
    relations = [
        {
            "relation_id": "rel_1",
            "source_memory_id": "mem_a",
            "target_memory_id": "mem_b",
            "relation_type": "SUPERSEDES",
        }
    ]
    graph = build_network_graph(memories, relations)
    assert graph.number_of_nodes() == 2
    assert graph.number_of_edges() == 1


def test_semantic_relations_skip_duplicates_self_and_existing_pairs():
    memories = [make_memory("mem_a", value="A"), make_memory("mem_b", value="B")]
    records = {
        "mem_a": record("mem_a", [1.0, 0.0]),
        "mem_b": record("mem_b", [0.9, 0.1]),
    }
    pairs = semantic_relations(
        memories,
        records,
        threshold=0.9,
        existing_pairs={frozenset(("mem_a", "mem_b"))},
    )
    assert pairs == []

    suggestions = semantic_relations(memories, records, threshold=0.9)
    assert len(suggestions) == 1
    assert suggestions[0]["source_memory_id"] != suggestions[0]["target_memory_id"]
    assert suggestions[0]["relation_type"] == "RELATED_TO"


def test_similarity_never_creates_contradiction_or_supersession():
    memories = [
        make_memory("mem_a", value="Berlin"),
        make_memory("mem_b", value="Munich"),
    ]
    records = {
        "mem_a": record("mem_a", [1.0, 0.0]),
        "mem_b": record("mem_b", [0.95, 0.05]),
    }
    suggestions = semantic_relations(memories, records, threshold=0.5)
    assert {item["relation_type"] for item in suggestions} == {"RELATED_TO"}


def test_graph_service_marks_semantic_edges_as_suggested(mongo_db):
    mongo_db["memories"].insert_many(
        [make_memory("mem_a", value="Berlin"), make_memory("mem_b", value="Munich")]
    )
    mongo_db["memory_embeddings"].insert_many(
        [record("mem_a", [1.0, 0.0]), record("mem_b", [0.95, 0.05])]
    )
    service = GraphService(mongo_db)
    graph = service.build(include_semantic=True, semantic_threshold=0.5)
    semantic = [edge for edge in graph["edges"] if edge.get("suggested")]
    assert semantic
    assert all(edge["relation_type"] == "RELATED_TO" for edge in semantic)
    assert all(edge["source"] != edge["target"] for edge in semantic)


def test_related_memory_service_prefers_stored_relations(mongo_db):
    mongo_db["memories"].insert_many(
        [make_memory("mem_a", value="Berlin"), make_memory("mem_b", value="Munich")]
    )
    mongo_db["memory_relations"].insert_one(
        {
            "relation_id": "rel_1",
            "source_memory_id": "mem_a",
            "target_memory_id": "mem_b",
            "relation_type": "SUPERSEDES",
            "created_at": None,
        }
    )
    mongo_db["memory_embeddings"].insert_many(
        [record("mem_a", [1.0, 0.0]), record("mem_b", [0.99, 0.01])]
    )

    result = RelatedMemoryService(mongo_db).related("mem_a", include_semantic=True)
    assert result["total"] == 1
    assert result["related"][0]["relation_type"] == "SUPERSEDES"
    assert result["related"][0]["suggested"] is False


def test_self_referencing_relation_is_ignored(mongo_db):
    mongo_db["memories"].insert_one(make_memory("mem_a", value="Berlin"))
    mongo_db["memory_relations"].insert_one(
        {
            "relation_id": "rel_self",
            "source_memory_id": "mem_a",
            "target_memory_id": "mem_a",
            "relation_type": "RELATED_TO",
        }
    )
    result = RelatedMemoryService(mongo_db).related("mem_a", include_semantic=False)
    assert result["related"] == []
