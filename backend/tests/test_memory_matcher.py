"""Candidate-to-memory matching."""

from __future__ import annotations

from app.reasoning.memory_matcher import MemoryMatcher


def _memory(memory_id: str, **overrides):
    base = {
        "memory_id": memory_id,
        "subject": "User",
        "attribute": "Programming Language",
        "value": "Python",
        "category": "Skills",
        "context": "technical skills",
        "status": "current",
        "valid_from": None,
        "valid_to": None,
    }
    base.update(overrides)
    return base


def _candidate(**overrides):
    base = {
        "subject": "User",
        "attribute": "Programming Language",
        "value": "Python",
        "category": "Skills",
        "context": "technical skills",
    }
    base.update(overrides)
    return base


def test_same_attribute_matches_even_when_values_differ():
    matcher = MemoryMatcher()

    matches = matcher.match(
        _candidate(value="Java"),
        [_memory("mem_python", value="Python")],
    )

    assert len(matches) == 1
    assert matches[0].memory["memory_id"] == "mem_python"
    assert matches[0].attribute_match == "exact"
    assert "same normalized attribute" in matches[0].reasons


def test_unrelated_memory_with_same_category_does_not_match():
    matcher = MemoryMatcher()

    matches = matcher.match(
        _candidate(attribute="Programming Language", value="Java"),
        [_memory("mem_python", value="Python")],
    )
    other = matcher.match(
        _candidate(attribute="UI Preference", value="Dark themes", category="Preferences"),
        [_memory("mem_employer", attribute="Employer", value="Acme", category="Work")],
    )

    assert len(matches) == 1  # same attribute is a real candidate
    assert other == []


def test_different_subject_is_never_matched():
    matcher = MemoryMatcher()

    matches = matcher.match(
        _candidate(subject="User"),
        [_memory("mem_other", subject="Colleague")],
    )

    assert matches == []


def test_archived_memories_and_self_are_excluded():
    matcher = MemoryMatcher()

    matches = matcher.match(
        _candidate(),
        [_memory("mem_archived", status="archived"), _memory("mem_self")],
        exclude_ids=["mem_self"],
    )

    assert matches == []


def test_context_and_category_affect_the_score():
    matcher = MemoryMatcher()

    same = matcher.match(_candidate(), [_memory("mem_same")])[0]
    different = matcher.match(
        _candidate(context="work"), [_memory("mem_work", context="personal")]
    )[0]

    assert same.score > different.score
    assert same.context_match is True
    assert different.context_match is False
    assert "different context" in different.reasons


def test_results_are_sorted_by_score_and_capped():
    matcher = MemoryMatcher(limit=2)
    existing = [
        _memory(f"mem_{index}", value="Python", context="technical skills")
        for index in range(5)
    ]

    matches = matcher.match(_candidate(), existing)

    assert len(matches) == 2
    assert matches[0].score >= matches[1].score
