"""Answer generation: grounding, fallback, refusal and local model use."""

from __future__ import annotations

from app.config import get_settings
from app.extraction.llm_extractor import OllamaError
from app.retrieval.answer_service import NO_EVIDENCE_MESSAGE, AnswerService
from tests.fakes import StubOllamaClient


def context():
    return {
        "items": [
            {
                "memory_id": "mem_edu",
                "subject": "User",
                "category": "Education",
                "attribute": "University",
                "value": "Gitam University",
                "status": "current",
                "validity": {"valid_from": None, "valid_to": None},
                "source": {"source": "Conversation", "source_text": "I study at Gitam."},
                "similarity_score": 0.82,
                "ranking_score": 0.9,
            }
        ],
        "memory_ids": ["mem_edu"],
        "text": "- [mem_edu] Education · University: Gitam University",
    }


def test_fallback_answer_is_evidence_backed_and_labelled():
    service = AnswerService(get_settings(), StubOllamaClient(ready=False))
    result = service.answer("Where do I study?", context())
    assert result["answer_source"] == "retrieval_fallback"
    assert "Gitam University" in result["answer"]
    assert "not used" in result["confidence_note"]
    assert "mem_edu" not in result["answer"]


def test_no_evidence_response_is_exact():
    service = AnswerService(get_settings(), StubOllamaClient(ready=True, response="Mars"))
    result = service.answer("Where do I study?", {"items": [], "memory_ids": [], "text": ""})
    assert result["answer"] == NO_EVIDENCE_MESSAGE
    assert result["answer_source"] == "no_evidence"


def test_ollama_answer_is_used_only_with_evidence():
    client = StubOllamaClient(ready=True, response="You study at Gitam University.")
    service = AnswerService(get_settings(), client)
    result = service.answer("Where do I study?", context())

    assert result["answer_source"] == "ollama"
    assert result["answer"] == "You study at Gitam University."
    assert "Gitam University" in client.prompts[0]
    assert "Do not use outside knowledge" in client.prompts[0]


def test_ollama_error_falls_back_without_crashing():
    client = StubOllamaClient(ready=True, error=OllamaError("connection refused"))
    service = AnswerService(get_settings(), client)
    result = service.answer("Where do I study?", context())
    assert result["answer_source"] == "retrieval_fallback"
    assert "Gitam University" in result["answer"]


def test_disabled_llm_uses_retrieval_fallback():
    client = StubOllamaClient(ready=True, response="Should not be called")
    service = AnswerService(get_settings(), client)
    result = service.answer("Where do I study?", context(), use_llm=False)
    assert result["answer_source"] == "retrieval_fallback"
    assert client.prompts == []
