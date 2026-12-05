"""Candidate storage, approval, rejection and provenance."""

from __future__ import annotations

import pytest

from app.config import Settings
from app.extraction.extractor import ExtractionEngine
from app.services.candidate_service import CandidateService
from app.services.event_service import EventService
from app.services.history_service import HistoryService
from app.services.memory_service import MemoryService


@pytest.fixture()
def services(mongo_db):
    events = EventService(mongo_db)
    history = HistoryService(mongo_db)
    memories = MemoryService(mongo_db, events, history)
    return CandidateService(mongo_db, memories, events)


def _candidates(text: str = "I know Python and Java.") -> list[dict]:
    engine = ExtractionEngine(
        Settings(
            extraction_provider="rules",
            mongodb_uri="mongodb://127.0.0.1:27017",
        )
    )
    return engine.extract(text).candidates


def test_persist_many_stores_pending_candidates(services, mongo_db):
    stored = services.persist_many(_candidates())
    assert len(stored) == 2
    assert mongo_db["memory_candidates"].count_documents({}) == 2
    assert all(item["status"] == "pending_review" for item in stored)
    assert stored[0]["candidate_id"].startswith("CAND-")
    assert stored[0]["extraction_method"] == "rules"


def test_list_filters_by_status_and_category(services):
    services.persist_many(_candidates("I know Python. I work at Google."))
    from app.utils.pagination import Pagination

    page = Pagination(page=1, limit=10)
    everything, total = services.list(page)
    assert total == 2
    skills, skill_total = services.list(page, category="Skills")
    assert skill_total == 1 and skills[0]["value"] == "Python"
    pending, pending_total = services.list(page, status="pending_review")
    assert pending_total == 2


def test_approval_creates_a_memory_and_marks_the_candidate(services, mongo_db):
    candidate = services.persist_many(_candidates("I know Python."))[0]
    reviewed, memory = services.approve(candidate["candidate_id"])

    assert reviewed["status"] == "approved"
    assert reviewed["reviewed_at"] is not None
    assert reviewed["memory_id"] == memory["memory_id"]
    assert memory["value"] == "Python"
    assert memory["category"] == "Skills"
    assert memory["status"] == "current"
    assert memory["source"] == "Conversation"
    assert mongo_db["memories"].count_documents({}) == 1
    assert mongo_db["memory_history"].count_documents({}) == 1

    # Provenance: the source row keeps the original sentence and candidate id.
    source = mongo_db["memory_sources"].find_one({"candidate_id": candidate["candidate_id"]})
    assert source is not None
    assert source["source_type"] == "extraction_candidate"
    assert source["source_text"] == "I know Python."
    assert source["memory_id"] == memory["memory_id"]
    assert memory["source_id"] == source["source_id"]

    event = mongo_db["memory_events"].find_one({"memory_id": memory["memory_id"]})
    assert event is not None
    assert candidate["candidate_id"] in event["explanation"]
    assert event["source"] == "Conversation"


def test_source_provenance_is_visible_in_memory_context(services):
    candidate = services.persist_many(_candidates("I live in Berlin."))[0]
    _, memory = services.approve(candidate["candidate_id"])
    assert "I live in Berlin." in memory["context"]


def test_duplicate_approval_is_rejected(services, mongo_db):
    candidate = services.persist_many(_candidates("I know Python."))[0]
    services.approve(candidate["candidate_id"])

    from app.utils.exceptions import InvalidStateError

    with pytest.raises(InvalidStateError) as error:
        services.approve(candidate["candidate_id"])
    assert error.value.code == "CANDIDATE_ALREADY_REVIEWED"
    assert mongo_db["memories"].count_documents({}) == 1


def test_approval_applies_reviewer_edits(services):
    candidate = services.persist_many(_candidates("I know Python."))[0]
    from app.schemas.candidate import CandidateApproveRequest

    reviewed, memory = services.approve(
        candidate["candidate_id"],
        CandidateApproveRequest(value="Python 3", confidence=0.99),
    )
    assert memory["value"] == "Python 3"
    assert memory["confidence"] == 0.99
    assert reviewed["value"] == "Python 3"


def test_rejection_preserves_candidate_without_a_memory(services, mongo_db):
    candidate = services.persist_many(_candidates("I know Python."))[0]
    from app.schemas.candidate import CandidateRejectRequest

    rejected = services.reject(
        candidate["candidate_id"], CandidateRejectRequest(reason="Not relevant")
    )
    assert rejected["status"] == "rejected"
    assert rejected["reviewed_at"] is not None
    assert rejected["rejection_reason"] == "Not relevant"
    assert mongo_db["memory_candidates"].count_documents({}) == 1
    assert mongo_db["memories"].count_documents({}) == 0


def test_rejected_candidate_cannot_be_approved(services):
    candidate = services.persist_many(_candidates("I know Python."))[0]
    services.reject(candidate["candidate_id"])

    from app.utils.exceptions import InvalidStateError

    with pytest.raises(InvalidStateError):
        services.approve(candidate["candidate_id"])


def test_missing_candidate_returns_not_found(services):
    from app.utils.exceptions import NotFoundError

    with pytest.raises(NotFoundError):
        services.get("CAND-DOESNOTEXIST")


def test_complete_past_interval_creates_a_historical_memory(services):
    candidates = _candidates("I worked at Google from 2020 to 2021.")
    candidate = services.persist_many(candidates)[0]
    _, memory = services.approve(candidate["candidate_id"])
    assert memory["status"] == "historical"
    assert memory["valid_to"] is not None
