"""Temporal parsing and validity-aware filtering."""

from __future__ import annotations

from datetime import datetime, timezone

from app.retrieval.query_parser import TemporalMode, parse_query
from app.retrieval.temporal_filter import (
    is_current,
    is_historical,
    matches_temporal_mode,
    validity_payload,
)
from tests.fakes import make_memory

PAST = datetime(2020, 1, 1, tzinfo=timezone.utc)
CLOSED = datetime(2022, 1, 1, tzinfo=timezone.utc)


def current_memory():
    return make_memory("mem_current", value="Gitam University")


def historical_memory():
    return make_memory(
        "mem_old",
        value="Delhi University",
        status="historical",
        valid_from=PAST,
        valid_to=CLOSED,
    )


def test_query_parser_detects_current_and_historical_cues():
    assert parse_query("Which university am I currently studying at?").temporal_mode is TemporalMode.CURRENT
    assert parse_query("Which university did I previously attend?").temporal_mode is TemporalMode.HISTORICAL
    plain = parse_query("Which university do I attend?")
    assert plain.temporal_mode is TemporalMode.ALL
    assert plain.ambiguous is False


def test_query_parser_flags_conflicting_cues_and_keeps_both():
    parsed = parse_query("I previously studied there but I am currently working")
    assert parsed.temporal_mode is TemporalMode.ALL
    assert parsed.ambiguous is True


def test_year_in_question_becomes_a_date_window():
    parsed = parse_query("Where did I work in 2019?")
    assert parsed.year == 2019
    assert parsed.date_from.year == 2019
    assert parsed.date_to.year == 2019


def test_current_mode_excludes_closed_interval():
    assert matches_temporal_mode(current_memory(), TemporalMode.CURRENT)
    assert not matches_temporal_mode(historical_memory(), TemporalMode.CURRENT)


def test_historical_mode_returns_closed_interval_only():
    assert matches_temporal_mode(historical_memory(), TemporalMode.HISTORICAL)
    assert not matches_temporal_mode(current_memory(), TemporalMode.HISTORICAL)


def test_all_mode_keeps_current_and_historical():
    assert matches_temporal_mode(current_memory(), TemporalMode.ALL)
    assert matches_temporal_mode(historical_memory(), TemporalMode.ALL)


def test_archived_is_never_retrieved():
    archived = make_memory("mem_gone", value="Old", status="archived")
    for mode in (TemporalMode.CURRENT, TemporalMode.HISTORICAL, TemporalMode.ALL):
        assert not matches_temporal_mode(archived, mode)


def test_unknown_validity_is_preserved_as_current_and_noted(mongo_db=None):
    unknown = make_memory("mem_unknown", value="Some fact")
    unknown.pop("valid_from")
    unknown.pop("valid_to")
    assert is_current(unknown)
    assert not is_historical(unknown)
    payload = validity_payload(unknown)
    assert payload["known"] is False
    assert matches_temporal_mode(unknown, TemporalMode.CURRENT)


def test_date_window_requires_overlap():
    memory = make_memory(
        "mem_window",
        value="Project",
        valid_from=datetime(2018, 1, 1, tzinfo=timezone.utc),
        valid_to=datetime(2019, 1, 1, tzinfo=timezone.utc),
    )
    inside = datetime(2018, 6, 1, tzinfo=timezone.utc)
    outside = datetime(2023, 6, 1, tzinfo=timezone.utc)
    assert matches_temporal_mode(memory, TemporalMode.ALL, date_from=inside, date_to=inside)
    assert not matches_temporal_mode(memory, TemporalMode.ALL, date_from=outside, date_to=outside)


def test_multiple_current_memories_can_be_returned():
    first = make_memory("mem_a", value="Gitam University")
    second = make_memory("mem_b", value="Stanford University")
    assert matches_temporal_mode(first, TemporalMode.CURRENT)
    assert matches_temporal_mode(second, TemporalMode.CURRENT)
