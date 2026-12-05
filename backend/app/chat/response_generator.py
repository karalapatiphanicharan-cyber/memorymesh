"""Response text for Phase 7 chat turns.

Personal-memory answers always come from ``RetrievalService.answer`` (Phase 6).
This module only adds general conversation generation and deterministic wording
for proposals and clarification. It never asserts that a write happened before
the approval endpoint succeeded.
"""

from __future__ import annotations

import logging
from typing import Any

from app.chat.prompt_builder import GENERAL_PROMPT
from app.config import Settings, get_settings
from app.extraction.llm_extractor import OllamaClient, OllamaError
from app.services.retrieval_service import RetrievalService

logger = logging.getLogger(__name__)

GENERAL_FALLBACK = (
    "I can answer questions from your stored memories and prepare new memories "
    "for your approval. The local language model is not available right now, so "
    "general conversation is limited. Ask me something like “Which university am "
    "I studying at?” or tell me a fact such as “I started learning Rust.”"
)


class ResponseGenerator:
    def __init__(
        self,
        retrieval: RetrievalService,
        settings: Settings | None = None,
        client: OllamaClient | None = None,
    ) -> None:
        self.retrieval = retrieval
        self.settings = settings or get_settings()
        self.client = client or OllamaClient(
            self.settings.ollama_base_url,
            self.settings.ollama_model,
            self.settings.ollama_timeout_seconds,
        )

    # ------------------------------------------------------------- memory answers
    def memory_answer(
        self,
        question: str,
        *,
        temporal_mode: str = "AUTO",
        use_llm: bool = True,
        conversation_context: str = "",
    ) -> dict[str, Any]:
        from app.schemas.retrieval import RetrievalAnswerRequest

        payload = RetrievalAnswerRequest(
            question=question[:500],
            temporal_mode=temporal_mode,
            use_llm=use_llm,
        )
        return self.retrieval.answer(
            payload, conversation_context=conversation_context or None
        )

    # --------------------------------------------------------- general conversation
    def general(
        self, message: str, *, conversation_context: str = "", use_llm: bool = True
    ) -> dict[str, Any]:
        if use_llm and self._ollama_ready():
            try:
                raw = self.client.complete(
                    GENERAL_PROMPT.format(
                        context=conversation_context or "(no earlier turns)",
                        message=message,
                    ),
                    num_predict=180,
                )
                answer = " ".join(raw.split()).strip()
                if answer:
                    return {"answer": answer, "answer_source": "ollama"}
            except OllamaError as exc:
                logger.info("General-model answer unavailable: %s", exc)
            except Exception:  # noqa: BLE001 - never fail a chat turn here
                logger.exception("Unexpected general-model failure")

        return {"answer": GENERAL_FALLBACK, "answer_source": "retrieval_fallback"}

    def _ollama_ready(self) -> bool:
        try:
            status = self.client.status()
        except Exception:  # noqa: BLE001 - availability probe never crashes
            return False
        return bool(status.reachable and status.model_installed)

    # ------------------------------------------------------------------ wordings
    @staticmethod
    def proposals_reply(proposals: list[dict[str, Any]]) -> str:
        pending = [item for item in proposals if item.get("status") == "pending"]
        duplicates = [item for item in proposals if item.get("status") == "duplicate"]
        if not proposals:
            return (
                "I couldn't identify a stable fact to remember in that message. "
                "Nothing was saved. Try a direct statement such as “I started "
                "learning Rust” or “I work at Google”."
            )

        parts: list[str] = []
        if pending:
            count = len(pending)
            parts.append(
                f"I found {count} possible {'memory' if count == 1 else 'memories'} "
                "in that message."
            )
            updates = [item for item in pending if item.get("kind") == "update"]
            if updates:
                parts.append(
                    "An existing memory may conflict, so the proposed change is "
                    "shown with the Phase 5 analysis before anything is written."
                )
            parts.append(
                "Review each proposal below — nothing is stored until you approve it."
            )
        if duplicates:
            parts.append(
                "One or more facts already appear to be stored, so they are marked "
                "as duplicates instead of creating another record."
            )
        return " ".join(parts)

    @staticmethod
    def deletion_reply(target: dict[str, Any]) -> str:
        return (
            f"I found this stored memory: “{target.get('attribute')}: "
            f"{target.get('value')}”. Deleting it archives the record and closes its "
            "validity window; history and audit records are retained. Nothing has "
            "been deleted yet — confirm below."
        )

    @staticmethod
    def clarification(question: str) -> str:
        return question
