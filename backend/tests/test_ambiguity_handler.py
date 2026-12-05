"""Ambiguity handling and manual review questions."""

from __future__ import annotations

from datetime import UTC, datetime

from app.reasoning.ambiguity_handler import review_questions
from app.reasoning.conflict_detector import ConflictDetector
from app.reasoning.decision_engine import DecisionEngine
from app.reasoning.memory_matcher import MemoryMatcher
from app.reasoning.temporal_reasoner import TemporalReasoner

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def _analyse(incoming, memories):
    matcher = MemoryMatcher()
    matches = matcher.match(incoming, memories)
    temporal = TemporalReasoner().assess(
        incoming, matches[0].memory if matches else None, now=NOW
    )
    detections = {
        match.memory["memory_id"]: ConflictDetector().detect(incoming, match, temporal)
        for match in matches
    }
    decision = DecisionEngine().decide(incoming, matches, detections, temporal)
    questions = review_questions(incoming, matches, decision, temporal)
    return decision, questions


def _memory(memory_id="mem_old", **overrides):
    base = {
        "memory_id": memory_id,
        "subject": "User",
        "attribute": "Location",
        "value": "Hyderabad",
        "category": "Personal",
        "context": "home",
        "status": "current",
        "valid_from": datetime(2024, 1, 1, tzinfo=UTC),
        "valid_to": None,
    }
    base.update(overrides)
    return base


def _incoming(**overrides):
    base = {
        "subject": "User",
        "attribute": "Location",
        "value": "Berlin",
        "category": "Personal",
        "context": "home",
        "source_text": "I live in Berlin.",
        "confidence": 0.9,
    }
    base.update(overrides)
    return base


def test_two_residences_produce_a_clarification_question():
    decision, questions = _analyse(
        _incoming(
            value="Hyderabad and Bengaluru",
            source_text="I live in Hyderabad and Bengaluru.",
        ),
        [_memory()],
    )

    assert decision.requires_review or questions
    assert any("more than one place" in question for question in questions)


def test_contradictory_preferences_need_review():
    decision, questions = _analyse(
        _incoming(
            attribute="UI Preference",
            value="Light themes",
            category="Preferences",
            source_text="I prefer light themes.",
        ),
        [
            _memory(
                attribute="UI Preference",
                value="Dark themes",
                category="Preferences",
            )
        ],
    )

    assert decision.decision.value == "COEXIST"
    assert decision.requires_review is True
    assert any("coexist" in question for question in questions)


def test_explicit_current_language_can_replace_with_receipt_time():
    decision, _ = _analyse(
        _incoming(
            source_text="I currently live in Berlin.",
        ),
        [_memory()],
    )

    assert decision.decision.value == "REPLACE"
    assert decision.requires_review is False


def test_multiple_functional_matches_require_a_choice():
    decision, questions = _analyse(
        _incoming(source_text="I moved to Berlin."),
        [
            _memory("mem_hyd"),
            _memory("mem_pune", value="Pune"),
        ],
    )

    assert decision.decision.value == "REPLACE"
    assert decision.requires_review is True
    assert any("Several existing memories" in question for question in questions)


def test_compatible_multi_valued_facts_need_no_questions():
    decision, questions = _analyse(
        _incoming(
            attribute="Programming Language",
            value="Java",
            category="Skills",
            source_text="I know Java.",
            context="technical",
        ),
        [
            _memory(
                attribute="Programming Language",
                value="Python",
                category="Skills",
                context="technical",
            )
        ],
    )

    assert decision.decision.value == "COEXIST"
    assert decision.requires_review is False
    assert questions == []
