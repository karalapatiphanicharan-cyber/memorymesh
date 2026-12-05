"""Conflict classification."""

from __future__ import annotations

from app.reasoning.conflict_detector import ConflictDetector
from app.reasoning.memory_matcher import MemoryMatcher
from app.reasoning.temporal_reasoner import TemporalReasoner


def _match(incoming, memory):
    return MemoryMatcher().match(incoming, [memory])[0]


def _detect(incoming, memory, now=None):
    temporal = TemporalReasoner().assess(incoming, memory, now=now)
    return ConflictDetector().detect(incoming, _match(incoming, memory), temporal)


def test_direct_contradiction_without_change_language():
    incoming = {
        "subject": "User",
        "attribute": "Location",
        "value": "Bengaluru",
        "category": "Personal",
        "context": "home",
        "source_text": "I live in Bengaluru.",
        "confidence": 0.9,
    }
    memory = {
        "memory_id": "mem_hyd",
        "subject": "User",
        "attribute": "Location",
        "value": "Hyderabad",
        "category": "Personal",
        "context": "home",
        "status": "current",
        "valid_from": None,
        "valid_to": None,
    }

    detection = _detect(incoming, memory)

    assert detection.conflict_type.value == "contradiction"
    assert detection.duplicate is False
    assert detection.explicit_change is False


def test_duplicate_is_detected_without_new_information():
    incoming = {
        "subject": "User",
        "attribute": "Programming Language",
        "value": "Python",
        "category": "Skills",
        "context": "technical",
        "source_text": "I know Python.",
        "confidence": 0.9,
    }
    memory = {
        "memory_id": "mem_py",
        "subject": "User",
        "attribute": "Programming Language",
        "value": "Python",
        "category": "Skills",
        "context": "technical",
        "status": "current",
        "valid_from": None,
        "valid_to": None,
    }

    detection = _detect(incoming, memory)

    assert detection.conflict_type.value == "duplicate"
    assert detection.duplicate is True


def test_refinement_adds_detail():
    incoming = {
        "subject": "User",
        "attribute": "Job Title",
        "value": "Senior Backend Engineer",
        "category": "Work",
        "context": "Acme",
        "source_text": "I am now a Senior Backend Engineer.",
        "confidence": 0.9,
    }
    memory = {
        "memory_id": "mem_role",
        "subject": "User",
        "attribute": "Job Title",
        "value": "Backend Engineer",
        "category": "Work",
        "context": "Acme",
        "status": "current",
        "valid_from": None,
        "valid_to": None,
    }

    detection = _detect(incoming, memory)

    assert detection.conflict_type.value == "refinement"
    assert detection.refinement is True


def test_explicit_move_supersedes_location():
    incoming = {
        "subject": "User",
        "attribute": "Location",
        "value": "Berlin",
        "category": "Personal",
        "context": "home",
        "source_text": "I moved to Berlin.",
        "confidence": 0.9,
    }
    memory = {
        "memory_id": "mem_hyd",
        "subject": "User",
        "attribute": "Location",
        "value": "Hyderabad",
        "category": "Personal",
        "context": "home",
        "status": "current",
        "valid_from": None,
        "valid_to": None,
    }

    detection = _detect(incoming, memory)

    assert detection.conflict_type.value == "supersede"
    assert detection.explicit_change is True


def test_stopping_a_language_is_detected_as_negation():
    incoming = {
        "subject": "User",
        "attribute": "Programming Language",
        "value": "Java",
        "category": "Skills",
        "context": "technical",
        "source_text": "I stopped learning Python and started learning Java.",
        "confidence": 0.9,
    }
    memory = {
        "memory_id": "mem_py",
        "subject": "User",
        "attribute": "Programming Language",
        "value": "Python",
        "category": "Skills",
        "context": "technical",
        "status": "current",
        "valid_from": None,
        "valid_to": None,
    }

    detection = _detect(incoming, memory)

    assert detection.conflict_type.value == "negation"
    assert detection.negated is True
    assert detection.explicit_change is True


def test_multi_valued_addition_is_not_a_contradiction():
    incoming = {
        "subject": "User",
        "attribute": "Programming Language",
        "value": "Java",
        "category": "Skills",
        "context": "technical",
        "source_text": "I know Java.",
        "confidence": 0.9,
    }
    memory = {
        "memory_id": "mem_py",
        "subject": "User",
        "attribute": "Programming Language",
        "value": "Python",
        "category": "Skills",
        "context": "technical",
        "status": "current",
        "valid_from": None,
        "valid_to": None,
    }

    detection = _detect(incoming, memory)

    assert detection.conflict_type.value == "additional"
    assert detection.explicit_change is False
