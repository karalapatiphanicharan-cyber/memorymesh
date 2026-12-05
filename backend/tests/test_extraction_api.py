"""HTTP tests for extraction and candidate review."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_extraction_service
from app.config import Settings
from app.extraction.extractor import ExtractionEngine
from app.main import create_app
from app.services.extraction_service import ExtractionService


def _service(provider: str = "rules") -> ExtractionService:
    settings = Settings(
        extraction_provider=provider,
        ollama_base_url="http://127.0.0.1:59999",
        ollama_timeout_seconds=1.0,
        mongodb_uri="mongodb://127.0.0.1:27017",
    )
    return ExtractionService(ExtractionEngine(settings))


def _client(service: ExtractionService | None = None) -> TestClient:
    application = create_app()
    application.dependency_overrides[get_extraction_service] = lambda: (
        service or _service()
    )
    return TestClient(application)


@pytest.fixture()
def api(mongo_db):
    client = _client()
    try:
        yield client
    finally:
        client.close()


def test_status_endpoint_reports_rules_provider(api):
    body = api.get("/api/extraction/status").json()
    assert body["provider"] == "rules"
    assert body["active_provider"] == "rules"
    assert body["fallback_available"] is True
    assert body["ollama_available"] is False


def test_status_endpoint_detects_unavailable_ollama(mongo_db):
    client = _client(_service("auto"))
    try:
        body = client.get("/api/extraction/status").json()
    finally:
        client.close()
    assert body["provider"] == "auto"
    assert body["ollama_available"] is False
    assert body["model_available"] is False
    assert body["active_provider"] == "rules"
    assert "not reachable" in body["message"]


def test_extract_returns_multiple_candidates_without_saving(api, mongo_db):
    response = api.post(
        "/api/extraction/extract",
        json={"text": "I know Python and Java.", "source_type": "user_input"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["extraction_method"] == "rules"
    assert body["candidate_count"] == 2
    assert [item["value"] for item in body["candidates"]] == ["Python", "Java"]
    first = body["candidates"][0]
    assert first["candidate_id"].startswith("CAND-")
    assert first["status"] == "pending_review"
    assert first["source_text"] == "I know Python and Java."
    assert first["category"] == "Skills"
    assert mongo_db["memory_candidates"].count_documents({}) == 0


def test_preview_is_stateless(api, mongo_db):
    response = api.post("/api/extraction/preview", json={"text": "I work at Google."})
    assert response.status_code == 200
    assert response.json()["candidate_count"] == 1
    assert mongo_db["memory_candidates"].count_documents({}) == 0


def test_process_persists_candidates(api, mongo_db):
    response = api.post(
        "/api/extraction/process",
        json={"text": "I know Python and Java.", "source_type": "user_input"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["candidate_count"] == 2
    assert mongo_db["memory_candidates"].count_documents({}) == 2

    listed = api.get("/api/candidates?status=pending_review").json()
    assert listed["total"] == 2
    assert len(listed["items"]) == 2

    filtered = api.get("/api/candidates?category=Skills").json()
    assert filtered["total"] == 2
    assert api.get("/api/candidates?category=Work").json()["total"] == 0


def test_get_candidate_and_missing_candidate(api):
    candidate = api.post(
        "/api/extraction/process", json={"text": "I know Python."}
    ).json()["candidates"][0]
    fetched = api.get(f"/api/candidates/{candidate['candidate_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["value"] == "Python"

    missing = api.get("/api/candidates/CAND-NOPE")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "CANDIDATE_NOT_FOUND"


def test_approve_creates_memory_visible_in_explorer(api):
    candidate = api.post(
        "/api/extraction/process", json={"text": "I know Python."}
    ).json()["candidates"][0]

    response = api.post(f"/api/candidates/{candidate['candidate_id']}/approve")
    assert response.status_code == 200
    body = response.json()
    assert body["candidate"]["status"] == "approved"
    memory_id = body["memory"]["memory_id"]

    memory = api.get(f"/api/memories/{memory_id}")
    assert memory.status_code == 200
    assert memory.json()["value"] == "Python"
    assert memory.json()["source"] == "Conversation"
    assert "I know Python." in memory.json()["context"]

    explorer = api.get("/api/memories?search=Python").json()
    assert explorer["total"] == 1

    analytics = api.get("/api/analytics/dashboard").json()
    assert analytics["total_memories"] == 1


def test_approve_applies_edits_from_the_reviewer(api):
    candidate = api.post(
        "/api/extraction/process", json={"text": "I prefer dark themes."}
    ).json()["candidates"][0]

    body = api.post(
        f"/api/candidates/{candidate['candidate_id']}/approve",
        json={"value": "Dark mode", "category": "Preferences"},
    ).json()
    assert body["memory"]["value"] == "Dark mode"
    assert body["candidate"]["value"] == "Dark mode"


def test_duplicate_approval_returns_conflict(api):
    candidate = api.post(
        "/api/extraction/process", json={"text": "I know Python."}
    ).json()["candidates"][0]
    url = f"/api/candidates/{candidate['candidate_id']}/approve"

    assert api.post(url).status_code == 200
    second = api.post(url)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "CANDIDATE_ALREADY_REVIEWED"
    assert api.get("/api/memories").json()["total"] == 1


def test_reject_keeps_candidate_and_creates_no_memory(api, mongo_db):
    candidate = api.post(
        "/api/extraction/process", json={"text": "I know Python."}
    ).json()["candidates"][0]

    rejected = api.post(
        f"/api/candidates/{candidate['candidate_id']}/reject",
        json={"reason": "Not relevant"},
    )
    assert rejected.status_code == 200
    body = rejected.json()
    assert body["status"] == "rejected"
    assert body["reviewed_at"] is not None
    assert body["rejection_reason"] == "Not relevant"
    assert mongo_db["memory_candidates"].count_documents({}) == 1
    assert mongo_db["memories"].count_documents({}) == 0

    # Rejection is terminal.
    assert api.post(f"/api/candidates/{candidate['candidate_id']}/approve").status_code == 409


def test_no_facts_returns_insufficient_without_candidates(api, mongo_db):
    response = api.post("/api/extraction/process", json={"text": "Hello there!"})
    assert response.status_code == 200
    body = response.json()
    assert body["candidate_count"] == 0
    assert body["candidates"] == []
    assert body["insufficient"] is True
    assert "No supported facts" in body["message"]
    assert mongo_db["memory_candidates"].count_documents({}) == 0


def test_invalid_requests_are_rejected(api):
    assert api.post("/api/extraction/extract", json={"text": ""}).status_code == 422
    assert (
        api.post(
            "/api/extraction/extract",
            json={"text": "I know Python.", "extra": True},
        ).status_code
        == 422
    )
    assert (
        api.post(
            "/api/extraction/extract", json={"text": "x" * 4001}
        ).status_code
        == 422
    )
    assert api.post("/api/extraction/extract", json={}).status_code == 422


def test_approve_rejects_unknown_fields(api):
    candidate = api.post(
        "/api/extraction/process", json={"text": "I know Python."}
    ).json()["candidates"][0]
    response = api.post(
        f"/api/candidates/{candidate['candidate_id']}/approve",
        json={"status": "approved"},
    )
    assert response.status_code == 422


def test_fallback_is_reported_when_the_model_is_down(mongo_db):
    client = _client(_service("auto"))
    try:
        body = client.post(
            "/api/extraction/extract", json={"text": "I know Python."}
        ).json()
    finally:
        client.close()
    assert body["extraction_method"] == "rules"
    assert body["fallback_used"] is True
    assert any("not reachable" in warning for warning in body["warnings"])
