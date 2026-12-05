"""Phase 6 HTTP endpoints: search, answer, embeddings, status, related, graph."""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np

from app.embeddings.embedding_service import EmbeddingService

EMBEDDING = [1.0, 0.0, 0.0, 0.0, 0.0]


def stub_query_embedding(monkeypatch):
    monkeypatch.setattr(
        EmbeddingService,
        "embed_query",
        lambda self, text: np.asarray(EMBEDDING, dtype=np.float32),
    )


def store_embedding(db, memory_id: str = "mem_02K4F91"):
    db["memory_embeddings"].insert_one(
        {
            "memory_id": memory_id,
            "embedding": EMBEDDING,
            "embedding_dimension": 5,
            "model_name": "fake-mini",
            "content_hash": "a" * 64,
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc),
        }
    )


def test_search_endpoint_returns_ranked_results(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    store_embedding(seeded_db)

    response = api.post(
        "/api/retrieval/search",
        json={
            "query": "Where do I live?",
            "top_k": 3,
            "min_similarity": 0.5,
            "temporal_mode": "ALL",
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] >= 1
    assert body["results"][0]["memory_id"] == "mem_02K4F91"
    assert body["results"][0]["similarity_score"] == 1.0
    assert "validity" in body["results"][0]
    assert body["temporal_mode"] == "ALL"


def test_search_validates_payload(api, seeded_db):
    response = api.post("/api/retrieval/search", json={"query": ""})
    assert response.status_code == 422


def test_answer_endpoint_uses_retrieval_fallback(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    store_embedding(seeded_db)
    monkeypatch.setattr(
        "app.retrieval.answer_service.AnswerService._ollama_ready",
        lambda self: False,
    )

    response = api.post(
        "/api/retrieval/answer",
        json={"question": "Where do I live?", "min_similarity": 0.5},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["answer_source"] == "retrieval_fallback"
    assert body["evidence"][0]["memory_id"] == "mem_02K4F91"
    assert body["memory_ids"] == ["mem_02K4F91"]


def test_answer_endpoint_refuses_without_evidence(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)

    response = api.post("/api/retrieval/answer", json={"question": "Where do I live?"})
    assert response.status_code == 200
    assert response.json()["answer_source"] == "no_evidence"


def test_embedding_generate_endpoint(api, seeded_db, monkeypatch):
    now = datetime.now(timezone.utc)

    def fake_generate(self, memory, force=False):
        return {
            "status": "created",
            "record": {
                "model_name": "fake-mini",
                "embedding_dimension": 5,
                "content_hash": "b" * 64,
                "created_at": now,
                "updated_at": now,
            },
        }

    monkeypatch.setattr(EmbeddingService, "generate_for_memory", fake_generate)
    response = api.post("/api/embeddings/generate/mem_02K4F91")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["memory_id"] == "mem_02K4F91"
    assert body["embedding_dimension"] == 5


def test_embedding_generate_unknown_memory(api, seeded_db):
    response = api.post("/api/embeddings/generate/mem_missing")
    assert response.status_code == 404


def test_embedding_backfill_endpoint(api, seeded_db, monkeypatch):
    monkeypatch.setattr(
        EmbeddingService,
        "backfill",
        lambda self, force=False, limit=500, only_missing=False: {
            "processed": 2,
            "created": 2,
            "updated": 0,
            "unchanged": 0,
            "failed": 0,
            "errors": [],
            "model_name": "fake-mini",
            "embedding_dimension": 5,
        },
    )
    response = api.post("/api/embeddings/backfill", json={"limit": 10})
    assert response.status_code == 200, response.text
    assert response.json()["created"] == 2


def test_embedding_status_endpoint(api, seeded_db):
    response = api.get("/api/embeddings/status")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["memories_total"] == 29
    assert body["memories_embedded"] == 0
    assert body["memories_missing"] == 29


def test_related_memory_endpoint(api, seeded_db):
    api.post(
        "/api/relations",
        json={
            "source_memory_id": "mem_01H8XQ2",
            "target_memory_id": "mem_02K4F91",
            "relation_type": "RELATED_TO",
        },
    )
    response = api.get("/api/memories/mem_01H8XQ2/related")
    assert response.status_code == 200, response.text
    body = response.json()
    ids = [item["memory_id"] for item in body["related"]]
    assert "mem_02K4F91" in ids
    assert body["related"][0]["suggested"] is False


def test_related_memory_endpoint_404(api, seeded_db):
    assert api.get("/api/memories/mem_missing/related").status_code == 404


def test_graph_semantic_edges_are_suggested(api, seeded_db):
    seeded_db["memory_embeddings"].insert_many(
        [
            {
                "memory_id": "mem_01H8XQ2",
                "embedding": [1.0, 0.0],
                "embedding_dimension": 2,
            },
            {
                "memory_id": "mem_02K4F91",
                "embedding": [0.95, 0.05],
                "embedding_dimension": 2,
            },
        ]
    )
    response = api.get(
        "/api/graph",
        params={"include_semantic": "true", "semantic_threshold": 0.5},
    )
    assert response.status_code == 200, response.text
    semantic = [edge for edge in response.json()["edges"] if edge.get("suggested")]
    assert semantic
    assert all(edge["relation_type"] == "RELATED_TO" for edge in semantic)


def test_graph_relation_type_filter(api, seeded_db):
    response = api.get("/api/graph", params={"relation_type": "SUPERSEDES"})
    assert response.status_code == 200
    edges = response.json()["edges"]
    assert edges
    assert all(edge["relation_type"] == "SUPERSEDES" for edge in edges)
