"""Extraction orchestration: choose a provider, validate, label the result.

Order of preference is configurable:

* ``auto``   — use Ollama when the configured model is installed, else rules;
* ``ollama`` — use the model, falling back only if enabled;
* ``rules``  — deterministic extraction only (tests, offline demos).

Fallbacks are explicit in the response (``extraction_method``,
``fallback_used`` and ``warnings``), never silent.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from uuid import uuid4

from app.config import Settings, get_settings
from app.extraction.confidence import label as confidence_label
from app.extraction.llm_extractor import LLMExtractor, OllamaClient, OllamaError
from app.extraction.rule_extractor import RuleExtractor
from app.models.candidate import CandidateStatus, ExtractionMethod
from app.utils.exceptions import ExtractionUnavailableError
from app.utils.object_id import utcnow


@dataclass
class ExtractionResult:
    extraction_method: ExtractionMethod
    provider: str
    model: str | None
    candidates: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    fallback_used: bool = False
    insufficient: bool = False
    message: str | None = None


def _candidate_id() -> str:
    return f"CAND-{uuid4().hex[:8].upper()}"


class ExtractionEngine:
    def __init__(
        self,
        settings: Settings | None = None,
        *,
        ollama_client: OllamaClient | None = None,
        llm_extractor: LLMExtractor | None = None,
        rule_extractor: RuleExtractor | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.client = ollama_client or OllamaClient(
            base_url=self.settings.ollama_base_url,
            model=self.settings.ollama_model,
            timeout_seconds=self.settings.ollama_timeout_seconds,
        )
        self.llm = llm_extractor or LLMExtractor(
            self.client, max_candidates=self.settings.extraction_max_candidates
        )
        self.rules = rule_extractor or RuleExtractor()

    # ------------------------------------------------------------------ status
    def status(self) -> dict:
        configured = self.settings.extraction_provider_name
        model = self.settings.ollama_model
        state = self.client.status()
        model_ready = state.reachable and state.model_installed
        active = (
            ExtractionMethod.OLLAMA
            if configured != "rules" and model_ready
            else ExtractionMethod.RULES
        )

        if configured == "rules":
            message = (
                "Rule-only mode is configured (EXTRACTION_PROVIDER=rules); "
                "the local model is not used."
            )
        elif model_ready:
            message = f"Local model '{model}' is ready."
        elif state.reachable:
            message = (
                f"Ollama is running, but model '{model}' is not installed. "
                f"Run `ollama pull {model}`, or extraction will use the rule fallback."
            )
        else:
            message = (
                f"Ollama is not reachable at {self.settings.ollama_base_url}. "
                "Extraction uses the deterministic rule fallback; install and start "
                "Ollama for free-form messages."
            )

        return {
            "provider": configured,
            "active_provider": active,
            "model": model,
            "ollama_available": state.reachable,
            "model_available": state.model_installed,
            "fallback_available": self.settings.extraction_fallback_enabled,
            "timeout_seconds": self.settings.ollama_timeout_seconds,
            "models": state.models,
            "message": message,
        }

    # ----------------------------------------------------------------- extract
    def extract(
        self,
        text: str,
        source_type: str = "user_input",
        provider: str | None = None,
    ) -> ExtractionResult:
        requested = (provider or self.settings.extraction_provider_name).strip().lower()
        if requested not in {"auto", "ollama", "rules"}:
            requested = "auto"

        # Rule-only extraction must never wait on a model probe.
        state = self.client.status() if requested != "rules" else None
        warnings: list[str] = []
        method = ExtractionMethod.RULES
        candidates: list[dict] = []

        if requested in {"auto", "ollama"}:
            ready = bool(state and state.reachable and state.model_installed)
            if ready:
                try:
                    candidates, llm_warnings = self.llm.extract(text, source_type)
                except OllamaError as exc:
                    warnings.append(f"Local model extraction failed: {exc}")
                    if not self.settings.extraction_fallback_enabled:
                        raise ExtractionUnavailableError(
                            "The local model is unavailable and fallback extraction is disabled."
                        ) from exc
                    warnings.append("Used the deterministic rule fallback instead.")
                else:
                    method = ExtractionMethod.OLLAMA
                    warnings.extend(llm_warnings)
            else:
                if state and state.reachable:
                    reason = (
                        f"Ollama is running but model '{self.settings.ollama_model}' is not installed."
                    )
                else:
                    reason = (
                        f"Ollama is not reachable at {self.settings.ollama_base_url}."
                    )
                warnings.append(reason)
                if not self.settings.extraction_fallback_enabled:
                    raise ExtractionUnavailableError(
                        f"{reason} Fallback extraction is disabled."
                    )
                warnings.append("Used the deterministic rule fallback instead.")

        if method is ExtractionMethod.RULES:
            candidates, rule_warnings = self.rules.extract(text, source_type)
            warnings.extend(rule_warnings)

        finalized = self._finalize(candidates, method)
        insufficient = not finalized
        message = None
        if insufficient:
            message = (
                "No supported facts were found in that message. Try a direct statement "
                "such as “I know Python”, “I work at Google” or “I am learning React”."
            )
            if requested != "rules" and not (
                state and state.reachable and state.model_installed
            ):
                message += (
                    " Free-form extraction needs a local Ollama model; install one to "
                    "handle sentences outside the rule patterns."
                )

        return ExtractionResult(
            extraction_method=method,
            provider=requested,  # type: ignore[arg-type]
            model=self.settings.ollama_model if method is ExtractionMethod.OLLAMA else None,
            candidates=finalized,
            warnings=warnings,
            fallback_used=method is ExtractionMethod.RULES and requested != "rules",
            insufficient=insufficient,
            message=message,
        )

    def _finalize(
        self, candidates: list[dict], method: ExtractionMethod
    ) -> list[dict]:
        now = utcnow()
        result: list[dict] = []
        for candidate in candidates[: self.settings.extraction_max_candidates]:
            item = dict(candidate)
            item.update(
                {
                    "candidate_id": _candidate_id(),
                    "extraction_method": method.value,
                    "status": CandidateStatus.PENDING_REVIEW.value,
                    "created_at": now,
                    "reviewed_at": None,
                    "memory_id": None,
                    "rejection_reason": None,
                    "confidence_label": confidence_label(item["confidence"]),
                }
            )
            result.append(item)
        return result
