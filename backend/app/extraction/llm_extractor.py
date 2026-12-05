"""Local LLM extraction through Ollama.

The client is intentionally small: list installed models, check availability,
and call ``/api/generate`` with a JSON format hint. Every fact is re-validated
and grounded in the original message; anything the model invents is dropped.
No paid API and no cloud dependency is involved.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from threading import Lock

import httpx

from app.extraction.categorizer import categorize
from app.extraction.confidence import for_llm
from app.extraction.date_extractor import extract_temporal
from app.extraction.normalizer import (
    collapse_whitespace,
    is_grounded,
    normalize_value,
)
from app.extraction.prompts import build_prompt
from app.extraction.validator import CandidateValidationError, validate_candidate


class OllamaError(RuntimeError):
    """A model request failed; callers may fall back to the rule extractor."""


class LLMOutputError(OllamaError):
    """The model answered, but not with usable JSON."""


@dataclass
class OllamaStatus:
    reachable: bool
    models: list[str] = field(default_factory=list)
    model_installed: bool = False
    error: str | None = None


def _extract_json(raw: str) -> dict | list:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError as exc:
                raise LLMOutputError("The local model returned invalid JSON.") from exc
        raise LLMOutputError("The local model returned invalid JSON.")


def _sentence_for(text: str, value: str) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text)
    for part in parts:
        if is_grounded(value, part):
            return part
    return text


class OllamaClient:
    """Thin synchronous client for a locally running Ollama server."""

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout_seconds: float = 30.0,
        *,
        status_ttl_seconds: float = 5.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._status_ttl = status_ttl_seconds
        self._status: OllamaStatus | None = None
        self._status_at = 0.0
        self._lock = Lock()

    # ------------------------------------------------------------------ status
    def _fetch_status(self) -> OllamaStatus:
        try:
            response = httpx.get(
                f"{self.base_url}/api/tags",
                timeout=min(3.0, self.timeout_seconds),
            )
            response.raise_for_status()
            payload = response.json()
            models = [
                str(item.get("name", "")).strip()
                for item in payload.get("models", [])
                if item.get("name")
            ]
            installed = any(
                name == self.model or name.split(":")[0] == self.model.split(":")[0]
                for name in models
            )
            return OllamaStatus(True, models, installed)
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            return OllamaStatus(
                False,
                [],
                False,
                f"{type(exc).__name__}: {exc}",
            )

    def status(self, force: bool = False) -> OllamaStatus:
        with self._lock:
            fresh = (
                self._status is not None
                and (time.monotonic() - self._status_at) < self._status_ttl
            )
            if fresh and not force:
                return self._status  # type: ignore[return-value]
            self._status = self._fetch_status()
            self._status_at = time.monotonic()
            return self._status

    # ------------------------------------------------------------------ request
    def generate(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0, "num_predict": 900},
        }
        try:
            response = httpx.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise OllamaError(
                f"The local model timed out after {self.timeout_seconds:g}s."
            ) from exc
        except httpx.HTTPError as exc:
            raise OllamaError(
                f"Ollama is not reachable at {self.base_url} ({type(exc).__name__})."
            ) from exc

        if response.status_code == 404:
            raise OllamaError(
                f"Model '{self.model}' is not installed. Run "
                f"`ollama pull {self.model}` and try again."
            )
        if response.status_code >= 400:
            raise OllamaError(
                f"Ollama returned HTTP {response.status_code} for model '{self.model}'."
            )

        try:
            body = response.json()
        except ValueError as exc:
            raise LLMOutputError("Ollama returned a non-JSON response.") from exc

        text = str(body.get("response", "")).strip()
        if not text:
            raise LLMOutputError("The local model returned an empty response.")
        return text

    def complete(self, prompt: str, num_predict: int = 300) -> str:
        """Plain-text completion (used by evidence-grounded answers)."""
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0, "num_predict": num_predict},
        }
        try:
            response = httpx.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise OllamaError(
                f"The local model timed out after {self.timeout_seconds:g}s."
            ) from exc
        except httpx.HTTPError as exc:
            raise OllamaError(
                f"Ollama is not reachable at {self.base_url} ({type(exc).__name__})."
            ) from exc
        if response.status_code >= 400:
            raise OllamaError(
                f"Ollama returned HTTP {response.status_code} for model '{self.model}'."
            )
        try:
            text = str(response.json().get("response", "")).strip()
        except ValueError as exc:
            raise LLMOutputError("Ollama returned a non-JSON response.") from exc
        if not text:
            raise LLMOutputError("The local model returned an empty response.")
        return text


class LLMExtractor:
    """Turn a message into validated candidates with a local model."""

    def __init__(self, client: OllamaClient, max_candidates: int = 20) -> None:
        self.client = client
        self.max_candidates = max_candidates

    def extract(
        self, text: str, source_type: str = "user_input"
    ) -> tuple[list[dict], list[str]]:
        raw = self.client.generate(build_prompt(text))
        payload = _extract_json(raw)

        if isinstance(payload, dict):
            facts = payload.get("facts", payload.get("candidates", []))
        else:
            facts = payload
        if not isinstance(facts, list):
            raise LLMOutputError("The model JSON did not contain a facts array.")

        candidates: list[dict] = []
        warnings: list[str] = []
        seen: set[tuple[str, str]] = set()

        for fact in facts[: self.max_candidates]:
            if not isinstance(fact, dict):
                warnings.append("Dropped a non-object fact returned by the model.")
                continue
            attribute = str(fact.get("attribute") or "").strip()
            value = normalize_value(str(fact.get("value") or ""))
            if not attribute or not value:
                warnings.append("Dropped a model fact without an attribute or value.")
                continue
            if not is_grounded(value, text):
                warnings.append(
                    f"Dropped “{value}”: the model returned a value that is not in the message."
                )
                continue

            key = (attribute.casefold(), value.casefold())
            if key in seen:
                continue
            seen.add(key)

            source_text = _sentence_for(text, value)
            local_temporal = extract_temporal(source_text).as_dict()
            model_expression = fact.get("temporal_expression")
            if model_expression and not local_temporal.get("temporal_expression"):
                local_temporal["temporal_expression"] = collapse_whitespace(
                    str(model_expression)
                )[:200]

            category = categorize(
                attribute, value, str(fact.get("category") or "") or None
            )
            context = collapse_whitespace(str(fact.get("context") or ""))[:200]
            confidence = for_llm(value, source_text, text)

            try:
                candidate = validate_candidate(
                    subject=str(fact.get("subject") or "User"),
                    attribute=attribute,
                    value=value,
                    category=category,
                    confidence=confidence,
                    temporal=local_temporal,
                    source_text=source_text,
                    source_type=source_type,
                    context=context,
                )
            except CandidateValidationError as exc:
                warnings.append(f"Dropped a model fact: {exc}")
                continue

            candidates.append(candidate)

        if facts and not candidates:
            raise LLMOutputError(
                "The model returned facts, but none could be validated against the message."
            )

        return candidates, warnings
