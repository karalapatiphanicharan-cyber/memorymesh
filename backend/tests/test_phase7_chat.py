"""Phase 7: conversations, multi-turn chat and controlled memory proposals."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import numpy as np
import pytest

from app.chat.intent_classifier import IntentClassifier
from app.config import get_settings
from app.conversations.context_manager import ContextManager
from app.embeddings.embedding_service import EmbeddingService
from app.models.conversation import IntentType

VECTOR = [1.0, 0.0, 0.0, 0.0, 0.0]


@pytest.fixture(autouse=True)
def no_local_models(monkeypatch):
    """No Ollama probe and no real Sentence Transformer in Phase 7 tests."""
    monkeypatch.setattr(
        "app.retrieval.answer_service.AnswerService._ollama_ready",
        lambda self: False,
    )
    monkeypatch.setattr(
        "app.chat.response_generator.ResponseGenerator._ollama_ready",
        lambda self: False,
    )
    monkeypatch.setattr(get_settings(), "chat_intent_llm_enabled", False)


def stub_query_embedding(monkeypatch):
    monkeypatch.setattr(
        EmbeddingService,
        "embed_query",
        lambda self, text: np.asarray(VECTOR, dtype=np.float32),
    )


def store_embedding(db, memory_id: str):
    now = datetime.now(timezone.utc)
    db["memory_embeddings"].insert_one(
        {
            "memory_id": memory_id,
            "embedding": VECTOR,
            "embedding_dimension": 5,
            "model_name": "fake-mini",
            "content_hash": "a" * 64,
            "created_at": now,
            "updated_at": now,
        }
    )


def new_conversation(api, title: str | None = None) -> str:
    payload = {"title": title} if title else {}
    response = api.post("/api/conversations", json=payload)
    assert response.status_code == 201, response.text
    return response.json()["conversation_id"]


def chat(api, conversation_id: str, message: str, **extra):
    return api.post(
        f"/api/chat/{conversation_id}/message",
        json={"message": message, **extra},
    )


# --------------------------------------------------------------------- CRUD
def test_conversation_lifecycle(api, mongo_db):
    created = api.post("/api/conversations", json={})
    assert created.status_code == 201
    conversation = created.json()
    assert conversation["title"] == "New conversation"
    assert conversation["message_count"] == 0
    assert conversation["status"] == "active"
    conversation_id = conversation["conversation_id"]

    listed = api.get("/api/conversations")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    renamed = api.patch(
        f"/api/conversations/{conversation_id}", json={"title": "Degree plans"}
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Degree plans"

    archived = api.patch(
        f"/api/conversations/{conversation_id}", json={"status": "archived"}
    )
    assert archived.json()["status"] == "archived"

    deleted = api.delete(f"/api/conversations/{conversation_id}")
    assert deleted.status_code == 200
    assert deleted.json()["success"] is True
    assert api.get(f"/api/conversations/{conversation_id}").status_code == 404


def test_invalid_conversation_id(api, mongo_db):
    assert api.get("/api/conversations/conv_missing").status_code == 404
    assert chat(api, "conv_missing", "Hello").status_code == 404
    assert (
        api.get("/api/conversations/conv_missing/messages").status_code == 404
    )


def test_message_validation(api, mongo_db):
    conversation_id = new_conversation(api)
    assert chat(api, conversation_id, "").status_code == 422
    assert chat(api, conversation_id, "x" * 4001).status_code == 422


def test_title_generated_from_first_message(api, mongo_db):
    conversation_id = new_conversation(api)
    response = chat(api, conversation_id, "Tell me a joke")
    assert response.status_code == 200, response.text
    conversation = api.get(f"/api/conversations/{conversation_id}").json()
    assert conversation["title"].startswith("Tell me a joke")
    assert conversation["message_count"] == 2


def test_messages_are_stored_in_order_and_paginated(api, mongo_db):
    conversation_id = new_conversation(api)
    chat(api, conversation_id, "Hello")
    chat(api, conversation_id, "Thanks")

    history = api.get(
        f"/api/conversations/{conversation_id}/messages", params={"limit": 2}
    )
    assert history.status_code == 200
    body = history.json()
    assert body["total"] == 4
    assert [item["role"] for item in body["items"]] == ["user", "assistant"]

    page_two = api.get(
        f"/api/conversations/{conversation_id}/messages",
        params={"page": 2, "limit": 2},
    ).json()
    assert [item["role"] for item in page_two["items"]] == ["user", "assistant"]


def test_deleting_conversation_keeps_long_term_memories(api, seeded_db):
    before = api.get("/api/memories/stats").json()["total"]
    conversation_id = new_conversation(api)
    chat(api, conversation_id, "Hello")
    api.delete(f"/api/conversations/{conversation_id}")
    assert api.get("/api/memories/stats").json()["total"] == before


def test_archived_conversation_rejects_messages(api, mongo_db):
    conversation_id = new_conversation(api)
    api.patch(f"/api/conversations/{conversation_id}", json={"status": "archived"})
    response = chat(api, conversation_id, "Hello")
    assert response.status_code in {404, 409}


# ------------------------------------------------------------- intent rules
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("What university do I study at?", IntentType.ASK_MEMORY),
        ("I study at Gitam University.", IntentType.ADD_MEMORY),
        ("I no longer study at my previous university.", IntentType.UPDATE_MEMORY),
        ("Forget my old project.", IntentType.DELETE_MEMORY),
        ("Tell me a joke.", IntentType.GENERAL_CONVERSATION),
        ("", IntentType.UNKNOWN),
    ],
)
def test_intent_classification(text, expected):
    classifier = IntentClassifier(client=None, llm_enabled=False)
    assert classifier.classify(text).intent is expected


def test_delete_intent_is_never_delegated_to_a_model():
    stub = SimpleNamespace(
        status=lambda: SimpleNamespace(reachable=True, model_installed=True),
        complete=lambda prompt, num_predict=8: "DELETE_MEMORY",
    )
    classifier = IntentClassifier(stub, llm_enabled=True)
    result = classifier.classify("Tell me about my day")
    # Deterministic rules answer first; the model cannot add a destructive label.
    assert result.intent is not IntentType.DELETE_MEMORY


# --------------------------------------------------------- multi-turn context
class _FakeRepository:
    def __init__(self, messages):
        self.messages = messages

    def recent_messages(self, conversation_id, limit):
        return self.messages[-limit:]


def test_follow_up_resolves_previous_question():
    repository = _FakeRepository(
        [
            {"role": "user", "content": "Which university am I studying at?"},
            {"role": "assistant", "content": "Gitam University."},
        ]
    )
    manager = ContextManager(repository)
    context = manager.build("conv_x")
    query, needs_clarification, _ = manager.resolve_retrieval_query(
        "Which degree am I pursuing there?", context
    )
    assert needs_clarification is False
    assert "Which university am I studying at?" in query


def test_ambiguous_follow_up_without_history_asks_for_clarification():
    manager = ContextManager(_FakeRepository([]))
    context = manager.build("conv_y")
    _, needs_clarification, question = manager.resolve_retrieval_query(
        "Which degree am I pursuing there?", context
    )
    assert needs_clarification is True
    assert question


# ------------------------------------------------------- retrieval answers
def test_chat_answers_from_retrieved_memory(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    store_embedding(seeded_db, "mem_02K4F91")
    conversation_id = new_conversation(api)

    response = chat(api, conversation_id, "Where do I live?")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["intent"] == "ASK_MEMORY"
    assert body["answer_source"] == "retrieval_fallback"
    assert body["citations"]
    assert body["citations"][0]["memory_id"] == "mem_02K4F91"
    assert body["memory_proposals"] == []


def test_chat_refuses_without_evidence(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    conversation_id = new_conversation(api)
    body = chat(api, conversation_id, "Where do I live?").json()
    assert body["answer_source"] == "no_evidence"
    assert body["citations"] == []
    assert "couldn't find enough relevant information" in body["response"]


def test_general_conversation_has_no_citations(api, mongo_db):
    conversation_id = new_conversation(api)
    body = chat(api, conversation_id, "Tell me a joke").json()
    assert body["intent"] == "GENERAL_CONVERSATION"
    assert body["citations"] == []
    assert body["memory_proposals"] == []


# ---------------------------------------------------------- memory proposals
def test_new_memory_is_proposed_not_saved(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    conversation_id = new_conversation(api)
    before = api.get("/api/memories/stats").json()["total"]

    body = chat(api, conversation_id, "I recently started learning Rust.").json()
    assert body["intent"] in {"ADD_MEMORY", "UPDATE_MEMORY"}
    assert body["memory_proposals"], body
    proposal = body["memory_proposals"][0]
    assert proposal["status"] == "pending"
    assert proposal["proposed"]["value"].lower().startswith("rust")
    assert proposal["candidate_id"]

    # Extraction + analysis never create a permanent memory.
    assert api.get("/api/memories/stats").json()["total"] == before


def test_duplicate_memory_is_flagged(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    created = api.post(
        "/api/memories",
        json={
            "subject": "User",
            "attribute": "Location",
            "value": "Rustville",
            "category": "Personal",
        },
    )
    assert created.status_code == 201
    conversation_id = new_conversation(api)
    body = chat(api, conversation_id, "I live in Rustville.").json()
    proposal = body["memory_proposals"][0]
    assert proposal["status"] == "duplicate"
    assert "already appears to be stored" in proposal["message"]

    approval = api.post(
        f"/api/chat/proposals/{proposal['proposal_id']}/approve", json={}
    )
    assert approval.status_code == 409


def test_approving_new_memory_creates_it(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    conversation_id = new_conversation(api)
    before = api.get("/api/memories/stats").json()["total"]
    body = chat(api, conversation_id, "I recently started learning Rust.").json()
    proposal = body["memory_proposals"][0]

    approval = api.post(
        f"/api/chat/proposals/{proposal['proposal_id']}/approve", json={}
    )
    assert approval.status_code == 200, approval.text
    result = approval.json()
    assert result["proposal"]["status"] == "approved"
    assert result["memory_id"]
    assert api.get("/api/memories/stats").json()["total"] == before + 1

    stored = api.get(f"/api/memories/{result['memory_id']}").json()
    assert stored["value"].lower().startswith("rust")
    assert stored["status"] == "current"


def test_proposal_editing_reanalyses_before_approval(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    conversation_id = new_conversation(api)
    body = chat(api, conversation_id, "I recently started learning Rust.").json()
    proposal_id = body["memory_proposals"][0]["proposal_id"]

    edited = api.patch(
        f"/api/chat/proposals/{proposal_id}",
        json={"value": "Rust 1.90", "attribute": "Programming Language"},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["proposed"]["value"] == "Rust 1.90"
    assert edited.json()["analysis"]["decision"]


def test_proposal_rejection_creates_no_memory(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    conversation_id = new_conversation(api)
    before = api.get("/api/memories/stats").json()["total"]
    body = chat(api, conversation_id, "I recently started learning Rust.").json()
    proposal_id = body["memory_proposals"][0]["proposal_id"]

    rejected = api.post(
        f"/api/chat/proposals/{proposal_id}/reject", json={"reason": "Not now"}
    )
    assert rejected.status_code == 200
    assert rejected.json()["proposal"]["status"] == "rejected"
    assert api.get("/api/memories/stats").json()["total"] == before
    assert (
        api.post(
            f"/api/chat/proposals/{proposal_id}/approve", json={}
        ).status_code
        == 409
    )


def test_conflict_aware_update_uses_phase5_resolution(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    created = api.post(
        "/api/memories",
        json={
            "subject": "User",
            "attribute": "Location",
            "value": "Hyderabad",
            "category": "Personal",
            "status": "current",
        },
    ).json()
    conversation_id = new_conversation(api)

    body = chat(
        api,
        conversation_id,
        "I no longer live in Hyderabad. I live in Berlin now.",
    ).json()
    assert body["intent"] == "UPDATE_MEMORY"
    proposal = body["memory_proposals"][0]
    assert proposal["decision"] == "REPLACE"
    assert proposal["requires_confirmation"] is True
    assert any(
        item["memory_id"] == created["memory_id"] for item in proposal["existing"]
    )

    approved = api.post(
        f"/api/chat/proposals/{proposal['proposal_id']}/approve", json={}
    )
    assert approved.status_code == 200, approved.text
    new_memory_id = approved.json()["memory_id"]

    old = api.get(f"/api/memories/{created['memory_id']}").json()
    new = api.get(f"/api/memories/{new_memory_id}").json()
    assert old["status"] == "historical"
    assert old["valid_to"] is not None
    assert new["status"] == "current"
    assert "Berlin" in new["value"]

    history = api.get(f"/api/memories/{created['memory_id']}/history").json()
    assert len(history["history"]) >= 2


# --------------------------------------------------------------- deletion
def test_deletion_requires_confirmation_and_archives(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    created = api.post(
        "/api/memories",
        json={
            "subject": "User",
            "attribute": "Location",
            "value": "Athens",
            "category": "Personal",
        },
    ).json()
    store_embedding(seeded_db, created["memory_id"])
    conversation_id = new_conversation(api)

    body = chat(api, conversation_id, "Forget my location in Athens.").json()
    assert body["intent"] == "DELETE_MEMORY"
    assert body["requires_confirmation"] is True
    proposal = body["memory_proposals"][0]
    assert proposal["kind"] == "delete"
    assert proposal["target_memory"]["memory_id"] == created["memory_id"]
    # Nothing deleted by the request alone.
    assert api.get(f"/api/memories/{created['memory_id']}").json()["status"] == "current"

    approved = api.post(
        f"/api/chat/proposals/{proposal['proposal_id']}/approve", json={}
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["memory_id"] == created["memory_id"]
    archived = api.get(f"/api/memories/{created['memory_id']}").json()
    assert archived["status"] == "archived"
    # Audit history survives the archive.
    assert api.get(f"/api/memories/{created['memory_id']}/history").status_code == 200


def test_ambiguous_deletion_asks_for_clarification(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    first = api.post(
        "/api/memories",
        json={
            "subject": "User",
            "attribute": "Location",
            "value": "Athens",
            "category": "Personal",
        },
    ).json()
    second = api.post(
        "/api/memories",
        json={
            "subject": "User",
            "attribute": "Location",
            "value": "Athens",
            "category": "Personal",
            "context": "summer home",
        },
    ).json()
    store_embedding(seeded_db, first["memory_id"])
    store_embedding(seeded_db, second["memory_id"])
    conversation_id = new_conversation(api)

    body = chat(api, conversation_id, "Forget my location in Athens.").json()
    assert body["requires_clarification"] is True
    assert body["memory_proposals"] == []
    assert "more than one" in body["response"].lower()
    assert api.get(f"/api/memories/{first['memory_id']}").json()["status"] == "current"


def test_delete_proposal_cannot_be_edited(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    created = api.post(
        "/api/memories",
        json={
            "subject": "User",
            "attribute": "Location",
            "value": "Athens",
            "category": "Personal",
        },
    ).json()
    store_embedding(seeded_db, created["memory_id"])
    conversation_id = new_conversation(api)
    body = chat(api, conversation_id, "Forget my location in Athens.").json()
    proposal_id = body["memory_proposals"][0]["proposal_id"]
    response = api.patch(
        f"/api/chat/proposals/{proposal_id}", json={"value": "Something else"}
    )
    assert response.status_code == 400


# --------------------------------------------------------- idempotency / misc
def test_duplicate_client_message_returns_stored_turn(api, mongo_db):
    conversation_id = new_conversation(api)
    payload = {"message": "Tell me a joke", "client_message_id": "client-1"}
    first = api.post(f"/api/chat/{conversation_id}/message", json=payload)
    assert first.status_code == 200
    messages_after_first = api.get(
        f"/api/conversations/{conversation_id}"
    ).json()["message_count"]

    second = api.post(f"/api/chat/{conversation_id}/message", json=payload)
    assert second.status_code == 200
    assert second.json()["deduplicated"] is True
    assert second.json()["message_id"] == first.json()["message_id"]
    assert (
        api.get(f"/api/conversations/{conversation_id}").json()["message_count"]
        == messages_after_first
    )


def test_conversation_history_hydrates_proposals(api, seeded_db, monkeypatch):
    stub_query_embedding(monkeypatch)
    conversation_id = new_conversation(api)
    body = chat(api, conversation_id, "I recently started learning Rust.").json()
    proposal_id = body["memory_proposals"][0]["proposal_id"]

    history = api.get(f"/api/chat/{conversation_id}/history").json()
    assistant = [m for m in history["items"] if m["role"] == "assistant"][-1]
    assert assistant["memory_proposals"][0]["proposal_id"] == proposal_id
    assert assistant["intent"] in {"ADD_MEMORY", "UPDATE_MEMORY"}


def test_unknown_proposal_returns_404(api, mongo_db):
    assert api.get("/api/chat/proposals/prop_missing").status_code == 404
