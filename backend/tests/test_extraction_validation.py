"""Validation tests: malformed candidates must never be accepted."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from app.extraction.validator import CandidateValidationError, validate_candidate


def _valid(**overrides):
    payload = {
        "subject": "User",
        "attribute": "programming_language",
        "value": "Python",
        "category": "Skills",
        "confidence": 0.9,
        "temporal": {},
        "source_text": "I know Python.",
        "context": "technical skills",
    }
    payload.update(overrides)
    return validate_candidate(**payload)


def test_valid_candidate_is_normalized():
    candidate = _valid()
    assert candidate["subject"] == "User"
    assert candidate["attribute"] == "Programming Language"
    assert candidate["category"] == "Skills"
    assert candidate["source_text"] == "I know Python."


def test_empty_subject_is_rejected():
    with pytest.raises(CandidateValidationError, match="subject"):
        _valid(subject="   ")


def test_empty_attribute_is_rejected():
    with pytest.raises(CandidateValidationError, match="attribute"):
        _valid(attribute="")


def test_empty_value_is_rejected():
    with pytest.raises(CandidateValidationError, match="value"):
        _valid(value="  ")


def test_missing_source_text_is_rejected():
    with pytest.raises(CandidateValidationError, match="source_text"):
        _valid(source_text="")


@pytest.mark.parametrize("confidence", [-0.1, 1.1])
def test_confidence_must_be_between_zero_and_one(confidence):
    with pytest.raises(CandidateValidationError, match="confidence"):
        _valid(confidence=confidence)


def test_unknown_category_hint_becomes_other_with_an_error():
    with pytest.raises(CandidateValidationError, match="unknown category"):
        _valid(category="Nonsense", attribute="Something unusual", value="Unmapped value")


def test_invalid_temporal_interval_is_rejected():
    now = datetime.now(UTC)
    with pytest.raises(CandidateValidationError, match="valid_to"):
        _valid(
            temporal={
                "valid_from": now,
                "valid_to": now - timedelta(days=3),
                "temporal_expression": "invalid",
            }
        )


def test_non_datetime_temporal_value_is_rejected():
    with pytest.raises(CandidateValidationError, match="ISO-8601"):
        _valid(temporal={"valid_from": "last month"})


def test_long_fields_are_rejected():
    with pytest.raises(CandidateValidationError, match="subject"):
        _valid(subject="x" * 121)
    with pytest.raises(CandidateValidationError, match="value"):
        _valid(value="x" * 2001)


def test_temporal_expression_is_preserved():
    candidate = _valid(temporal={"temporal_expression": "last month"})
    assert candidate["temporal"]["temporal_expression"] == "last month"
    assert candidate["temporal"]["valid_from"] is None


def test_confidence_is_rounded():
    assert _valid(confidence=0.8765)["confidence"] == 0.88
