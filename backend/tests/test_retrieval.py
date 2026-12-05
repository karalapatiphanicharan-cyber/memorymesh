"""Semantic retrieval: wording, filters, top-k, thresholds and empty states."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.config import get_settings
from app.embeddings.embedding_service import EmbeddingService
from app.retrieval.answer_service import AnswerService
from app.schemas.retrieval import RetrievalAnswerRequest, RetrievalSearchRequest
from app.services.retrieval_service import RetrievalService
from tests.fakes import FakeEmbeddingModel, StubOllamaClient, make_memory


def build_service(db, *, answers=None):
    embeddings = EmbeddingService(db, model=FakeEmbeddingModel())
    return RetrievalService(db, embeddings=embeddings, answers=answers), embeddings


def seed_memory(db, embeddings, memory):
    db["memories"].insert_one(memory)
    embeddings.generate_for_memory(memory)


def test_different_wording_retrieves_the_right_memory(mongo_db):
    service, embeddings = build_service(mongo_db)
    target = make_memory("mem_edu", value="Gitam University", context="Undergraduate education")
    seed_memory(mongo_db, embeddings, target)
    seed_memory(
        mongo_db,
        embeddings,
        make_memory(
            "mem_work",
            value="Acme Corp",
            attribute="Employer",
            category="Work",
        ),
    )

    response = service.search(
        RetrievalSearchRequest(query="Where am I pursuing my engineering degree?")
    )

    assert response["total"] >= 1
    assert response["results"][0]["memory_id"] == "mem_edu"
    assert response["results"][0]["similarity_score"] > 0.35
    assert response["results"][0]["ranking_score"] >= response["results"][0]["similarity_score"]


def test_top_k_limits_results(mongo_db):
    service, embeddings = build_service(mongo_db)
    seed_memory(mongo_db, embeddings, make_memory("mem_a", value="Gitam University"))
    seed_memory(mongo_db, embeddings, make_memory("mem_b", value="Stanford University"))

    response = service.search(
        RetrievalSearchRequest(query="Which university do I study at?", top_k=1)
    )
    assert response["total"] == 1


def test_similarity_threshold_excludes_unrelated_memories(mongo_db):
    service, embeddings = build_service(mongo_db)
    seed_memory(
        mongo_db,
        embeddings,
        make_memory(
            "mem_city",
            value="Berlin",
            attribute="Location",
            category="Personal",
        ),
    )

    response = service.search(
        RetrievalSearchRequest(query="Which engineering degree am I studying?", min_similarity=0.5)
    )
    assert response["total"] == 0


def test_category_filter_is_applied_before_search(mongo_db):
    service, embeddings = build_service(mongo_db)
    seed_memory(mongo_db, embeddings, make_memory("mem_edu", value="Gitam University"))
    seed_memory(
        mongo_db,
        embeddings,
        make_memory(
            "mem_work",
            value="Engineering manager",
            attribute="Role",
            category="Work",
        ),
    )

    response = service.search(
        RetrievalSearchRequest(query="engineering degree", category="Work")
    )
    assert [item["memory_id"] for item in response["results"]] == ["mem_work"]


def test_archived_memories_are_excluded(mongo_db):
    service, embeddings = build_service(mongo_db)
    seed_memory(
        mongo_db,
        embeddings,
        make_memory("mem_archived", value="Old University", status="archived"),
    )
    response = service.search(RetrievalSearchRequest(query="Which university?"))
    assert response["total"] == 0


def test_empty_database_returns_no_results(mongo_db):
    service, _ = build_service(mongo_db)
    response = service.search(RetrievalSearchRequest(query="Where do I study?"))
    assert response["results"] == []
    assert response["total"] == 0


def test_memories_without_embeddings_are_not_retrieved(mongo_db):
    service, _ = build_service(mongo_db)
    mongo_db["memories"].insert_one(make_memory("mem_no_vec", value="Gitam University"))
    response = service.search(RetrievalSearchRequest(query="Which university?"))
    assert response["total"] == 0


def test_answer_uses_retrieval_fallback_without_ollama(mongo_db):
    service, embeddings = build_service(
        mongo_db,
        answers=AnswerService(get_settings(), StubOllamaClient(ready=False)),
    )
    seed_memory(mongo_db, embeddings, make_memory("mem_edu", value="Gitam University"))

    response = service.answer(
        RetrievalAnswerRequest(question="Where am I studying?", use_llm=True)
    )

    assert response["answer_source"] == "retrieval_fallback"
    assert "Gitam University" in response["answer"]
    assert response["memory_ids"] == ["mem_edu"]
    assert response["evidence"][0]["source"]["source"] == "Manual entry"


def test_answer_refuses_when_nothing_is_retrieved(mongo_db):
    service, _ = build_service(
        mongo_db,
        answers=AnswerService(get_settings(), StubOllamaClient(ready=False)),
    )
    response = service.answer(
        RetrievalAnswerRequest(question="What is my favourite planet?")
    )
    assert response["answer_source"] == "no_evidence"
    assert response["answer"] == (
        "I couldn't find enough relevant information in your stored memories "
        "to answer this question."
    )
    assert response["evidence"] == []


def test_no_evidence_never_calls_a_model(mongo_db):
    client = StubOllamaClient(ready=True, response="Jupiter")
    service, _ = build_service(mongo_db, answers=AnswerService(get_settings(), client))
    response = service.answer(RetrievalAnswerRequest(question="What is my favourite planet?"))
    assert response["answer_source"] == "no_evidence"
    assert client.prompts == []


def test_ranking_scores_are_not_probabilities(mongo_db):
    service, embeddings = build_service(mongo_db)
    seed_memory(mongo_db, embeddings, make_memory("mem_edu", value="Gitam University"))
    result = service.search(RetrievalSearchRequest(query="engineering degree"))["results"][0]
    assert 0.0 <= result["similarity_score"] <= 1.0
    assert 0.0 <= result["ranking_score"] <= 1.0
    assert "metadata_bonus" in result["factors"]
