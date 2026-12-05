"""Resolution engine and reasoning API integration."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.models.reasoning import DecisionType
from app.reasoning.resolution_engine import ResolutionEngine
from app.utils.object_id import utcnow


def _memory_payload(**overrides):
    payload = {
        "subject": "User",
        "attribute": "Location",
        "value": "Hyderabad",
        "category": "Personal",
        "context": "home",
        "confidence": 0.9,
        "source": "Manual entry",
        "valid_from": "2024-01-01T00:00:00Z",
    }
    payload.update(overrides)
    return payload


def _create_memory(api, **overrides):
    response = api.post("/api/memories", json=_memory_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


def _candidate(**overrides):
    document = {
        "candidate_id": "CAND-TEST0001",
        "subject": "User",
        "attribute": "Location",
        "value": "Berlin",
        "category": "Personal",
        "context": "home",
        "source_text": "I moved to Berlin.",
        "source_type": "user_input",
        "confidence": 0.92,
        "extraction_method": "rules",
        "temporal": {
            "valid_from": None,
            "valid_to": None,
            "temporal_expression": None,
        },
        "status": "pending_review",
        "created_at": utcnow(),
        "reviewed_at": None,
        "memory_id": None,
        "rejection_reason": None,
    }
    document.update(overrides)
    return document


def _insert_candidate(db, **overrides):
    document = _candidate(**overrides)
    db["memory_candidates"].insert_one(document)
    return document


def test_replace_preserves_history_relations_events_and_provenance(api, mongo_db):
    old = _create_memory(api)
    candidate = _insert_candidate(mongo_db)

    analysis = api.post(f"/api/reasoning/analyze/{candidate['candidate_id']}")
    assert analysis.status_code == 200, analysis.text
    body = analysis.json()
    assert body["decision"] == "REPLACE"
    assert body["requires_review"] is False
    assert [item["memory_id"] for item in body["matched_memories"]] == [
        old["memory_id"]
    ]
    assert body["matched_memory_ids"] == [old["memory_id"]]

    resolved = api.post(f"/api/reasoning/resolve/{candidate['candidate_id']}")
    assert resolved.status_code == 200, resolved.text
    result = resolved.json()
    assert result["analysis"]["resolution_status"] == "resolved"
    assert result["candidate"]["status"] == "approved"
    assert result["memory"]["value"] == "Berlin"
    assert result["memory"]["status"] == "current"
    assert set(result["affected_memory_ids"]) == {
        old["memory_id"],
        result["memory"]["memory_id"],
    }

    historical = api.get(f"/api/memories/{old['memory_id']}").json()
    assert historical["status"] == "historical"
    assert historical["valid_to"] is not None

    # Historical memory remains accessible.
    assert api.get(f"/api/memories/{old['memory_id']}").status_code == 200
    history = api.get(f"/api/memories/{old['memory_id']}/history").json()
    assert any(entry["change_type"] == "REPLACED" for entry in history["history"])

    source = mongo_db["memory_sources"].find_one(
        {"candidate_id": candidate["candidate_id"]}
    )
    assert source is not None
    assert source["source_text"] == "I moved to Berlin."
    assert source["memory_id"] == result["memory"]["memory_id"]

    relation = mongo_db["memory_relations"].find_one(
        {
            "source_memory_id": result["memory"]["memory_id"],
            "target_memory_id": old["memory_id"],
            "relation_type": "SUPERSEDES",
        }
    )
    assert relation is not None

    old_events = api.get(f"/api/memories/{old['memory_id']}/events").json()
    assert any(item["event_type"] == "REPLACED" for item in old_events["items"])
    new_events = api.get(
        f"/api/memories/{result['memory']['memory_id']}/events"
    ).json()
    assert any(item["event_type"] == "CONFLICT_RESOLVED" for item in new_events["items"])

    conflicts = api.get("/api/conflicts").json()
    recorded = [item for item in conflicts["items"] if item["new_memory_id"] == result["memory"]["memory_id"]]
    assert len(recorded) == 1
    assert recorded[0]["resolution"] == "REPLACE"
    assert recorded[0]["decision_type"] == "REPLACE"
    assert recorded[0]["status"] == "resolved"


def test_duplicate_resolution_is_prevented(api, mongo_db):
    _create_memory(api)
    candidate = _insert_candidate(mongo_db)
    api.post(f"/api/reasoning/analyze/{candidate['candidate_id']}")
    assert api.post(f"/api/reasoning/resolve/{candidate['candidate_id']}").status_code == 200

    duplicate = api.post(f"/api/reasoning/resolve/{candidate['candidate_id']}")
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] in {
        "REASONING_STATE_INVALID",
        "REASONING_ALREADY_RESOLVED",
    }


def test_modify_amends_the_existing_record_without_a_new_memory(api, mongo_db):
    old = _create_memory(
        api,
        attribute="Job Title",
        value="Backend Engineer",
        category="Work",
        context="Acme",
    )
    candidate = _insert_candidate(
        mongo_db,
        attribute="Job Title",
        value="Senior Backend Engineer",
        category="Work",
        context="Acme",
        source_text="I am now a Senior Backend Engineer.",
    )

    analysis = api.post(f"/api/reasoning/analyze/{candidate['candidate_id']}").json()
    assert analysis["decision"] == "MODIFY"

    result = api.post(f"/api/reasoning/resolve/{candidate['candidate_id']}").json()
    assert result["candidate"]["status"] == "approved"
    assert result["candidate"]["memory_id"] == old["memory_id"]
    assert mongo_db["memories"].count_documents({}) == 1

    updated = api.get(f"/api/memories/{old['memory_id']}").json()
    assert updated["value"] == "Senior Backend Engineer"
    assert updated["status"] == "current"

    history = api.get(f"/api/memories/{old['memory_id']}/history").json()
    assert any(entry["change_type"] == "UPDATED" for entry in history["history"])
    assert mongo_db["memory_sources"].count_documents(
        {"candidate_id": candidate["candidate_id"], "memory_id": old["memory_id"]}
    ) == 1


def test_coexist_creates_a_new_linked_memory(api, mongo_db):
    old = _create_memory(
        api,
        attribute="Programming Language",
        value="Python",
        category="Skills",
        context="technical skills",
    )
    candidate = _insert_candidate(
        mongo_db,
        attribute="Programming Language",
        value="Java",
        category="Skills",
        context="technical skills",
        source_text="I know Java.",
    )

    analysis = api.post(f"/api/reasoning/analyze/{candidate['candidate_id']}").json()
    assert analysis["decision"] == "COEXIST"
    assert analysis["requires_review"] is False

    result = api.post(f"/api/reasoning/resolve/{candidate['candidate_id']}").json()
    assert result["memory"]["status"] == "current"
    assert mongo_db["memories"].count_documents({}) == 2
    assert api.get(f"/api/memories/{old['memory_id']}").json()["status"] == "current"

    relation = mongo_db["memory_relations"].find_one(
        {
            "source_memory_id": result["memory"]["memory_id"],
            "target_memory_id": old["memory_id"],
            "relation_type": "RELATED_TO",
        }
    )
    assert relation is not None


def test_reject_duplicate_keeps_candidate_and_creates_no_memory(api, mongo_db):
    old = _create_memory(
        api,
        attribute="Programming Language",
        value="Python",
        category="Skills",
        context="technical skills",
    )
    candidate = _insert_candidate(
        mongo_db,
        attribute="Programming Language",
        value="Python",
        category="Skills",
        context="technical skills",
        source_text="I know Python.",
    )

    analysis = api.post(f"/api/reasoning/analyze/{candidate['candidate_id']}").json()
    assert analysis["decision"] == "REJECT"
    assert analysis["requires_review"] is False
    result = api.post(f"/api/reasoning/resolve/{candidate['candidate_id']}").json()

    assert result["memory"] is None
    assert result["candidate"]["status"] == "rejected"
    assert result["candidate"]["rejection_reason"]
    assert mongo_db["memories"].count_documents({}) == 1
    assert api.get(f"/api/memories/{old['memory_id']}").json()["status"] == "current"


def test_needs_review_requires_confirmation_and_allows_a_different_decision(api, mongo_db):
    old = _create_memory(
        api,
        attribute="UI Preference",
        value="Dark themes",
        category="Preferences",
        context="personal",
    )
    candidate = _insert_candidate(
        mongo_db,
        attribute="UI Preference",
        value="Light themes",
        category="Preferences",
        context="personal",
        source_text="I prefer light themes.",
    )
    analysis = api.post(f"/api/reasoning/analyze/{candidate['candidate_id']}").json()
    assert analysis["requires_review"] is True
    assert analysis["review_status"] == "needs_review"

    queue = api.get("/api/reasoning/review").json()
    assert queue["total"] == 1
    assert queue["items"][0]["candidate_id"] == candidate["candidate_id"]

    refused = api.post(f"/api/reasoning/resolve/{candidate['candidate_id']}")
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "REVIEW_REQUIRED"

    confirmed = api.post(
        f"/api/reasoning/{candidate['candidate_id']}/confirm",
        json={"decision": "REPLACE", "note": "The user changed the theme."},
    )
    assert confirmed.status_code == 200, confirmed.text
    result = confirmed.json()
    assert result["candidate"]["status"] == "approved"
    assert api.get(f"/api/memories/{old['memory_id']}").json()["status"] == "historical"
    assert api.get("/api/reasoning/review").json()["total"] == 0


def test_temporal_replacement_uses_the_explicit_start_date(api, mongo_db):
    old = _create_memory(api)
    candidate = _insert_candidate(
        mongo_db,
        temporal={
            "valid_from": datetime(2026, 6, 1, tzinfo=UTC),
            "valid_to": None,
            "temporal_expression": "in June 2026",
        },
        source_text="I moved to Berlin in June 2026.",
    )

    analysis = api.post(f"/api/reasoning/analyze/{candidate['candidate_id']}").json()
    assert analysis["decision"] == "REPLACE"
    assert analysis["temporal"]["old_valid_to"].startswith("2026-06-01")

    result = api.post(f"/api/reasoning/resolve/{candidate['candidate_id']}").json()
    historical = api.get(f"/api/memories/{old['memory_id']}").json()
    assert historical["valid_to"].startswith("2026-06-01")
    assert result["memory"]["valid_from"].startswith("2026-06-01")


def test_clarification_is_preserved_and_reanalysed(api, mongo_db):
    _create_memory(
        api,
        attribute="UI Preference",
        value="Dark themes",
        category="Preferences",
        context="personal",
    )
    candidate = _insert_candidate(
        mongo_db,
        attribute="UI Preference",
        value="Light themes",
        category="Preferences",
        context="personal",
        source_text="I prefer light themes.",
    )
    api.post(f"/api/reasoning/analyze/{candidate['candidate_id']}")

    clarified = api.post(
        f"/api/reasoning/{candidate['candidate_id']}/clarify",
        json={"clarification": "It changed last month."},
    )
    assert clarified.status_code == 200, clarified.text
    body = clarified.json()
    assert body["candidate"]["clarification"] == "It changed last month."
    assert "Clarification" in body["candidate"]["context"]
    assert body["decision"] == "REPLACE"


def test_invalid_candidate_is_rejected_by_analysis(api, mongo_db):
    _create_memory(api)
    candidate = _insert_candidate(mongo_db, value="")

    response = api.post(f"/api/reasoning/analyze/{candidate['candidate_id']}")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_failed_resolution_rolls_back_partial_writes(mongo_db, monkeypatch):
    now = utcnow()
    mongo_db["memories"].insert_one(
        {
            "memory_id": "mem_existing",
            "subject": "User",
            "attribute": "Location",
            "value": "Hyderabad",
            "category": "Personal",
            "context": "home",
            "confidence": 0.9,
            "source": "Manual entry",
            "source_id": None,
            "valid_from": datetime(2024, 1, 1, tzinfo=UTC),
            "valid_to": None,
            "created_at": now,
            "updated_at": now,
            "status": "current",
        }
    )
    candidate = _candidate(candidate_id="CAND-ROLLBACK")
    mongo_db["memory_candidates"].insert_one(candidate)
    analysis = {
        "decision": "REPLACE",
        "confidence": 0.92,
        "explanation": "Explicit move.",
        "conflict_type": "supersede",
        "matched_memory_ids": ["mem_existing"],
        "affected_memory_ids": ["mem_existing"],
        "temporal": {
            "relation": "transition",
            "sufficient": True,
            "new_valid_from": now,
            "old_valid_to": now,
        },
    }

    def boom(*args, **kwargs):
        raise RuntimeError("simulated write failure")

    monkeypatch.setattr(ResolutionEngine, "_update_old", boom)
    engine = ResolutionEngine(mongo_db)

    with pytest.raises(RuntimeError):
        engine.execute(candidate, analysis, DecisionType.REPLACE)

    assert mongo_db["memories"].count_documents({}) == 1
    assert mongo_db["memories"].find_one({})["status"] == "current"
    assert mongo_db["memory_candidates"].find_one({})["status"] == "pending_review"
    assert mongo_db["memory_history"].count_documents({}) == 0
    assert mongo_db["memory_events"].count_documents({}) == 0
