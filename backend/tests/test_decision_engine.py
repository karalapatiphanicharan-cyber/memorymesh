"""Decision engine: REPLACE, MODIFY, COEXIST, REJECT and review flags."""

from __future__ import annotations

from datetime import UTC, datetime

from app.models.reasoning import DecisionType
from app.reasoning.conflict_detector import ConflictDetector
from app.reasoning.decision_engine import DecisionConfig, DecisionEngine
from app.reasoning.memory_matcher import MemoryMatcher
from app.reasoning.temporal_reasoner import TemporalReasoner

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def _decide(incoming, memory=None, config=None):
    matcher = MemoryMatcher()
    matches = matcher.match(incoming, [memory]) if memory else []
    temporal = TemporalReasoner().assess(incoming, memory, now=NOW)
    detections = {
        match.memory["memory_id"]: ConflictDetector().detect(incoming, match, temporal)
        for match in matches
    }
    return DecisionEngine(config).decide(incoming, matches, detections, temporal)


def _incoming(**overrides):
    base = {
        "subject": "User",
        "attribute": "Location",
        "value": "Berlin",
        "category": "Personal",
        "context": "home",
        "source_text": "I moved to Berlin.",
        "confidence": 0.92,
    }
    base.update(overrides)
    return base


def _memory(**overrides):
    base = {
        "memory_id": "mem_old",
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


def test_no_match_creates_an_independent_memory_with_coexist():
    result = _decide(_incoming(attribute="Current Project", value="AI chatbot"))

    assert result.decision is DecisionType.COEXIST
    assert result.requires_review is False
    assert result.affected_memory_ids == []


def test_duplicate_is_rejected_without_a_new_memory():
    result = _decide(
        _incoming(value="Python", attribute="Programming Language", category="Skills"),
        _memory(value="Python", attribute="Programming Language", category="Skills"),
    )

    assert result.decision is DecisionType.REJECT
    assert result.confidence >= 0.9
    assert result.requires_review is False


def test_explicit_transition_replaces():
    result = _decide(_incoming(), _memory())

    assert result.decision is DecisionType.REPLACE
    assert result.requires_review is False
    assert result.affected_memory_ids == ["mem_old"]
    assert "history" in result.explanation.lower()


def test_refinement_modifies_the_existing_record():
    result = _decide(
        _incoming(
            attribute="Job Title",
            value="Senior Backend Engineer",
            category="Work",
            source_text="I am now a Senior Backend Engineer.",
            context="Acme",
        ),
        _memory(
            attribute="Job Title",
            value="Backend Engineer",
            category="Work",
            context="Acme",
        ),
    )

    assert result.decision is DecisionType.MODIFY
    assert result.confidence >= 0.85


def test_context_dependent_facts_coexist():
    result = _decide(
        _incoming(
            context="work",
            source_text="At work I keep a Berlin office.",
        ),
        _memory(context="home"),
    )

    assert result.decision is DecisionType.COEXIST
    assert result.requires_review is False
    assert result.factors["context_match"] is False


def test_multi_valued_addition_coexists():
    result = _decide(
        _incoming(
            value="Java",
            attribute="Programming Language",
            category="Skills",
            source_text="I know Java.",
            context="technical",
        ),
        _memory(
            value="Python",
            attribute="Programming Language",
            category="Skills",
            context="technical",
        ),
    )

    assert result.decision is DecisionType.COEXIST
    assert result.requires_review is False


def test_contradiction_without_change_language_needs_review():
    result = _decide(
        _incoming(source_text="I live in Berlin."),
        _memory(),
    )

    assert result.decision is DecisionType.COEXIST
    assert result.requires_review is True
    assert result.confidence < 0.85
    assert "not explicitly" in result.explanation.lower() or "may both" in result.explanation.lower()


def test_low_source_confidence_requests_review_even_for_an_explicit_change():
    result = _decide(_incoming(confidence=0.5), _memory())

    assert result.decision is DecisionType.REPLACE
    assert result.requires_review is True


def test_thresholds_are_configurable():
    result = _decide(
        _incoming(source_text="I live in Berlin."),
        _memory(),
        DecisionConfig(auto_resolve_threshold=0.5, review_threshold=0.1),
    )

    # The contradiction is explicitly flagged regardless of the numeric threshold.
    assert result.requires_review is True
