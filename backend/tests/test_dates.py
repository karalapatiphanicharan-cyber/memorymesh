"""Temporal extraction: resolve only what the message states."""

from __future__ import annotations

from datetime import UTC, datetime

from app.extraction.date_extractor import extract_temporal

REFERENCE = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def test_currently_sets_valid_from_without_inventing_valid_to():
    temporal = extract_temporal("I am currently building a chatbot.", REFERENCE)
    assert temporal.temporal_expression == "currently"
    assert temporal.valid_from == REFERENCE
    assert temporal.valid_to is None


def test_previously_closes_the_interval_at_reference_time():
    temporal = extract_temporal("I previously worked at Google.", REFERENCE)
    assert temporal.temporal_expression == "previously"
    assert temporal.valid_from is None
    assert temporal.valid_to == REFERENCE


def test_relative_expression_is_preserved_and_not_converted():
    temporal = extract_temporal("I started learning React last month.", REFERENCE)
    assert temporal.temporal_expression == "last month"
    assert temporal.valid_from is None
    assert temporal.valid_to is None


def test_started_learning_alone_does_not_invent_a_date():
    temporal = extract_temporal("I started learning React.", REFERENCE)
    assert temporal.temporal_expression == "started learning"
    assert temporal.valid_from is None


def test_month_without_year_is_not_resolved():
    temporal = extract_temporal("I moved to Berlin in September.", REFERENCE)
    assert temporal.temporal_expression == "in September"
    assert temporal.valid_from is None


def test_month_with_year_resolves_to_month_start():
    temporal = extract_temporal("I moved in September 2025.", REFERENCE)
    assert temporal.temporal_expression == "in September 2025"
    assert temporal.valid_from == datetime(2025, 9, 1, tzinfo=UTC)
    assert temporal.valid_to is None


def test_since_without_year_is_not_resolved():
    temporal = extract_temporal("I have known Java since January.", REFERENCE)
    assert temporal.temporal_expression == "since January"
    assert temporal.valid_from is None


def test_since_with_year_resolves_to_year_start():
    temporal = extract_temporal("I have known Java since 2023.", REFERENCE)
    assert temporal.temporal_expression == "since 2023"
    assert temporal.valid_from == datetime(2023, 1, 1, tzinfo=UTC)


def test_until_resolves_to_end_of_month():
    temporal = extract_temporal("I worked there until March 2024.", REFERENCE)
    assert temporal.temporal_expression == "until March 2024"
    assert temporal.valid_to == datetime(2024, 3, 31, 23, 59, 59, 999999, tzinfo=UTC)


def test_explicit_range_resolves_both_bounds():
    temporal = extract_temporal("I worked there from 2022 to 2024.", REFERENCE)
    assert temporal.temporal_expression == "from 2022 to 2024"
    assert temporal.valid_from == datetime(2022, 1, 1, tzinfo=UTC)
    assert temporal.valid_to == datetime(2024, 12, 31, 23, 59, 59, 999999, tzinfo=UTC)


def test_year_range_with_dash():
    temporal = extract_temporal("I studied there 2019-2022.", REFERENCE)
    assert temporal.valid_from == datetime(2019, 1, 1, tzinfo=UTC)
    assert temporal.valid_to == datetime(2022, 12, 31, 23, 59, 59, 999999, tzinfo=UTC)


def test_iso_date():
    temporal = extract_temporal("I joined on 2024-03-15.", REFERENCE)
    assert temporal.valid_from == datetime(2024, 3, 15, tzinfo=UTC)


def test_no_expression_returns_empty_temporal():
    temporal = extract_temporal("I know Python.", REFERENCE)
    assert temporal.valid_from is None
    assert temporal.valid_to is None
    assert temporal.temporal_expression is None
