"""Temporal reasoning and validity intervals."""

from __future__ import annotations

from datetime import UTC, datetime

from app.reasoning.temporal_reasoner import TemporalReasoner

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def _memory(**overrides):
    base = {
        "memory_id": "mem_old",
        "subject": "User",
        "attribute": "Location",
        "value": "Hyderabad",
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
        "source_text": "I live in Berlin.",
        "context": "home",
        "temporal": {},
    }
    base.update(overrides)
    return base


def test_explicit_move_closes_at_receipt_time_when_no_date_is_known():
    assessment = TemporalReasoner().assess(
        _incoming(source_text="I moved to Berlin."), _memory(), now=NOW
    )

    assert assessment.relation == "transition"
    assert assessment.sufficient is True
    assert assessment.old_valid_to == NOW
    assert assessment.new_valid_from == NOW


def test_unknown_temporal_information_does_not_close_the_old_interval():
    assessment = TemporalReasoner().assess(
        _incoming(source_text="I live in Berlin."), _memory(), now=NOW
    )

    assert assessment.relation == "unknown"
    assert assessment.sufficient is False
    assert assessment.old_valid_to is None


def test_explicit_start_date_is_used_for_the_boundary():
    assessment = TemporalReasoner().assess(
        _incoming(
            source_text="I moved to Berlin in June 2026.",
            temporal={"valid_from": datetime(2026, 6, 1, tzinfo=UTC)},
        ),
        _memory(),
        now=NOW,
    )

    assert assessment.relation == "transition"
    assert assessment.old_valid_to == datetime(2026, 6, 1, tzinfo=UTC)
    assert assessment.new_valid_from == datetime(2026, 6, 1, tzinfo=UTC)


def test_completed_past_interval_is_a_backfill_not_a_replacement():
    assessment = TemporalReasoner().assess(
        _incoming(
            value="Delhi",
            source_text="I lived in Delhi from 2020 to 2021.",
            temporal={
                "valid_from": datetime(2020, 1, 1, tzinfo=UTC),
                "valid_to": datetime(2021, 12, 31, 23, 59, tzinfo=UTC),
            },
        ),
        _memory(),
        now=NOW,
    )

    assert assessment.relation == "backfill"
    assert assessment.old_valid_to is None
    assert assessment.new_valid_to.year == 2021


def test_disjoint_intervals_coexist():
    assessment = TemporalReasoner().assess(
        _incoming(
            value="Delhi",
            source_text="I lived in Delhi in 2022.",
            temporal={"valid_from": datetime(2022, 1, 1, tzinfo=UTC)},
        ),
        _memory(valid_to=datetime(2021, 1, 1, tzinfo=UTC), status="historical"),
        now=NOW,
    )

    assert assessment.relation == "disjoint"
    assert assessment.sufficient is True


def test_a_newer_record_alone_does_not_close_the_old_interval():
    assessment = TemporalReasoner().assess(
        _incoming(source_text="I also like Berlin."), _memory(), now=NOW
    )

    assert assessment.old_valid_to is None
    assert assessment.relation == "unknown"


def test_month_only_expression_is_preserved_without_inventing_a_date():
    assessment = TemporalReasoner().assess(
        _incoming(
            source_text="I am moving to Berlin last month.",
            temporal={"temporal_expression": "last month"},
        ),
        _memory(),
        now=NOW,
    )

    assert assessment.expression == "last month"
    assert assessment.new_valid_from is None
    assert assessment.old_valid_to is None
