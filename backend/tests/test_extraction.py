"""Extraction engine tests that do not need a running model."""

from __future__ import annotations

import pytest

from app.config import Settings
from app.extraction.extractor import ExtractionEngine
from app.extraction.llm_extractor import (
    LLMExtractor,
    LLMOutputError,
    OllamaClient,
    OllamaStatus,
)
from app.extraction.rule_extractor import RuleExtractor


def _extract(text: str):
    return RuleExtractor().extract(text)[0]


def _pairs(text: str) -> list[tuple[str, str]]:
    return [(item["attribute"], item["value"]) for item in _extract(text)]


# --------------------------------------------------------------- single facts
def test_single_skill_fact():
    candidates = _extract("I know Python.")
    assert len(candidates) == 1
    assert candidates[0]["value"] == "Python"
    assert candidates[0]["attribute"] == "Programming Language"
    assert candidates[0]["category"] == "Skills"
    assert candidates[0]["source_text"] == "I know Python."


def test_employer_fact():
    assert _pairs("I work at Google.") == [("Employer", "Google")]


def test_location_fact():
    assert _pairs("I live in Berlin.") == [("Location", "Berlin")]


def test_preference_fact():
    assert _pairs("I prefer dark themes.") == [("UI Preference", "Dark themes")]


def test_goal_fact():
    assert _pairs("My goal is to become an AI engineer.") == [
        ("Career Goal", "AI engineer")
    ]


def test_project_fact():
    assert _pairs("I am currently building an AI chatbot.") == [
        ("Current Project", "AI chatbot")
    ]


def test_personal_facts():
    assert _pairs("My name is Alex.") == [("Name", "Alex")]
    assert _pairs("I am 25 years old.") == [("Age", "25")]


# ------------------------------------------------------------- multiple facts
def test_multiple_facts_in_one_paragraph():
    text = (
        "I am studying B.Tech Computer Science. I know Python and Java. "
        "I started learning React last month. I am currently building an AI chatbot."
    )
    pairs = _pairs(text)
    assert ("Education", "B.Tech Computer Science") in pairs
    assert ("Programming Language", "Python") in pairs
    assert ("Programming Language", "Java") in pairs
    assert ("Learning Framework", "React") in pairs
    assert ("Current Project", "AI chatbot") in pairs
    assert len(pairs) == 5


def test_comma_separated_facts_are_separated():
    pairs = _pairs(
        "I am a CSE student, know Java and Python, and currently developing a portfolio website."
    )
    assert ("Education", "CSE student") in pairs
    assert ("Programming Language", "Java") in pairs
    assert ("Programming Language", "Python") in pairs
    assert ("Current Project", "Portfolio website") in pairs
    assert len(pairs) == 4


def test_interest_and_technology_are_distinct_categories():
    assert _extract("I am interested in machine learning.")[0]["category"] == "Interests"
    tool = _extract("I use Docker.")[0]
    assert tool["category"] == "Technology"
    assert tool["value"] == "Docker"


# ------------------------------------------------------------------ negation
def test_negated_skill_is_not_extracted():
    candidates = _extract("I stopped learning Python and now focus only on Java.")
    assert [(c["attribute"], c["value"]) for c in candidates] == [
        ("Programming Language", "Java")
    ]


# ------------------------------------------------------------------- no facts
def test_ambiguous_input_returns_no_candidates():
    assert _extract("Hello there, how are you?") == []


def test_empty_input_returns_no_candidates():
    assert _extract("") == []


# -------------------------------------------------------------- temporal text
def test_relative_expression_is_preserved_without_invented_date():
    candidate = _extract("I started learning React last month.")[0]
    assert candidate["temporal"]["temporal_expression"] == "last month"
    assert candidate["temporal"]["valid_from"] is None
    assert candidate["temporal"]["valid_to"] is None


def test_current_marker_sets_valid_from_only():
    candidate = _extract("I am currently building an AI chatbot.")[0]
    assert candidate["temporal"]["temporal_expression"] == "currently"
    assert candidate["temporal"]["valid_from"] is not None
    assert candidate["temporal"]["valid_to"] is None


# ------------------------------------------------------------- LLM validation
class FakeOllama:
    def __init__(self, payload: str, status: OllamaStatus | None = None) -> None:
        self.payload = payload
        self._status = status or OllamaStatus(True, ["test:1b"], True)

    def status(self, force: bool = False) -> OllamaStatus:
        return self._status

    def generate(self, prompt: str) -> str:
        return self.payload


def _llm(payload: str) -> LLMExtractor:
    return LLMExtractor(FakeOllama(payload), max_candidates=10)


def test_llm_extracts_and_normalizes():
    payload = """{"facts": [
        {"subject": "User", "attribute": "programming_language", "value": "Python",
         "category": "skills", "context": "technical skills",
         "temporal_expression": null, "confidence": 0.99}
    ]}"""
    candidates, warnings = _llm(payload).extract("I know Python.")
    assert warnings == []
    assert candidates[0]["attribute"] == "Programming Language"
    assert candidates[0]["category"] == "Skills"
    # The model's self-reported 0.99 is ignored; evidence decides the score.
    assert candidates[0]["confidence"] == 0.85


def test_llm_hallucinated_value_is_rejected():
    payload = """{"facts": [
        {"subject": "User", "attribute": "Employer", "value": "Google",
         "category": "Work", "context": "employment"}
    ]}"""
    with pytest.raises(LLMOutputError):
        _llm(payload).extract("I work at Microsoft.")


def test_engine_never_stores_a_hallucinated_value():
    client = FakeOllama(
        '{"facts": [{"attribute": "Employer", "value": "Google"}]}'
    )
    engine = ExtractionEngine(
        _settings(extraction_provider="auto"),
        ollama_client=client,  # type: ignore[arg-type]
        llm_extractor=LLMExtractor(client, max_candidates=5),  # type: ignore[arg-type]
    )
    result = engine.extract("I work at Microsoft.")
    assert result.extraction_method.value == "rules"
    assert [c["value"] for c in result.candidates] == ["Microsoft"]


def test_llm_invalid_json_raises():
    try:
        _llm("this is not json").extract("I know Python.")
    except LLMOutputError:
        pass
    else:  # pragma: no cover
        raise AssertionError("invalid JSON should raise LLMOutputError")


def test_llm_markdown_fence_is_tolerated():
    payload = '```json\n{"facts": [{"attribute": "Location", "value": "Berlin"}]}\n```'
    candidates, _ = _llm(payload).extract("I live in Berlin.")
    assert candidates[0]["category"] == "Personal"


# ------------------------------------------------------------------- fallback
def _settings(**overrides) -> Settings:
    base = dict(
        extraction_provider="auto",
        ollama_base_url="http://127.0.0.1:59999",
        ollama_model="test:1b",
        ollama_timeout_seconds=1.0,
        mongodb_uri="mongodb://127.0.0.1:27017",
    )
    base.update(overrides)
    return Settings(**base)


def test_engine_falls_back_when_ollama_is_unavailable():
    engine = ExtractionEngine(_settings())
    result = engine.extract("I know Python.")
    assert result.extraction_method.value == "rules"
    assert result.fallback_used is True
    assert result.candidates[0]["value"] == "Python"
    assert any("not reachable" in warning for warning in result.warnings)
    assert result.candidates[0]["extraction_method"] == "rules"


def test_engine_uses_model_when_available():
    client = FakeOllama(
        '{"facts": [{"attribute": "Location", "value": "Berlin"}]}',
    )
    engine = ExtractionEngine(
        _settings(extraction_provider="auto"),
        ollama_client=client,  # type: ignore[arg-type]
        llm_extractor=LLMExtractor(client, max_candidates=5),  # type: ignore[arg-type]
    )
    result = engine.extract("I live in Berlin.")
    assert result.extraction_method.value == "ollama"
    assert result.fallback_used is False
    assert result.candidates[0]["extraction_method"] == "ollama"


def test_engine_falls_back_on_invalid_model_json():
    client = FakeOllama("not json")
    engine = ExtractionEngine(
        _settings(extraction_provider="auto"),
        ollama_client=client,  # type: ignore[arg-type]
        llm_extractor=LLMExtractor(client, max_candidates=5),  # type: ignore[arg-type]
    )
    result = engine.extract("I know Python.")
    assert result.extraction_method.value == "rules"
    assert any("invalid JSON" in warning for warning in result.warnings)
    assert result.candidates[0]["value"] == "Python"


def test_engine_reports_insufficient_when_nothing_supported():
    engine = ExtractionEngine(_settings(extraction_provider="rules"))
    result = engine.extract("Hello there!")
    assert result.insufficient is True
    assert result.candidates == []
    assert "No supported facts" in (result.message or "")


def test_status_reports_model_availability():
    client = FakeOllama("", OllamaStatus(True, ["other:1b"], False))
    engine = ExtractionEngine(
        _settings(extraction_provider="ollama"),
        ollama_client=client,  # type: ignore[arg-type]
    )
    status = engine.status()
    assert status["ollama_available"] is True
    assert status["model_available"] is False
    assert status["active_provider"].value == "rules"
    assert "not installed" in status["message"]
