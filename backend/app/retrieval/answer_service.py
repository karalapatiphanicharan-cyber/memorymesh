"""Evidence-grounded answers.

The local Ollama model is used when it is reachable and the configured model is
installed. Otherwise a deterministic retrieval-based summary is returned. If no
memory passed the retrieval threshold, the service refuses to answer: general
model knowledge is never used to fill gaps in the user's personal memory.
"""

from __future__ import annotations

import logging
from typing import Any

from app.config import Settings, get_settings
from app.extraction.llm_extractor import OllamaClient, OllamaError

logger = logging.getLogger(__name__)

NO_EVIDENCE_MESSAGE = (
    "I couldn't find enough relevant information in your stored memories "
    "to answer this question."
)

PROMPT = """You answer questions about a user using ONLY the stored memory evidence below.
Rules:
- Do not use outside knowledge or invent personal facts.
- If the evidence does not answer the question, say that plainly.
- Keep the answer to one or two short sentences.
- Do not mention memory IDs unless the user asks.
- Recent conversation is context for follow-up wording only; it is not evidence.

Recent conversation (context only):
{conversation}

Evidence:
{evidence}

Question: {question}

Answer:"""


class AnswerService:
    def __init__(
        self,
        settings: Settings | None = None,
        client: OllamaClient | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.client = client or OllamaClient(
            self.settings.ollama_base_url,
            self.settings.ollama_model,
            self.settings.ollama_timeout_seconds,
        )

    def _ollama_ready(self) -> bool:
        try:
            status = self.client.status()
        except Exception:  # noqa: BLE001 - availability must never crash a request
            return False
        return bool(status.reachable and status.model_installed)

    @staticmethod
    def _fallback_answer(context: dict[str, Any]) -> str:
        items = context.get("items") or []
        if not items:
            return NO_EVIDENCE_MESSAGE
        top = items[0]
        sentences = [
            f"{top['attribute']}: {top['value']} "
            f"({top['status']}, {str(top['category']).lower()})."
        ]
        for item in items[1:3]:
            sentences.append(f"Also {item['attribute']}: {item['value']}.")
        return "Based on your stored memories: " + " ".join(sentences)

    def answer(
        self,
        question: str,
        context: dict[str, Any],
        *,
        use_llm: bool = True,
        conversation_context: str | None = None,
    ) -> dict[str, Any]:
        items = context.get("items") or []
        if not items:
            return {
                "answer": NO_EVIDENCE_MESSAGE,
                "answer_source": "no_evidence",
                "confidence_note": (
                    "No stored memory passed the similarity threshold, so no "
                    "answer was generated."
                ),
            }

        if use_llm and self._ollama_ready():
            try:
                raw = self.client.complete(
                    PROMPT.format(
                        evidence=context.get("text", ""),
                        question=question,
                        conversation=conversation_context or "(no earlier turns)",
                    )
                )
                answer = " ".join(raw.split()).strip()
                if answer:
                    return {
                        "answer": answer,
                        "answer_source": "ollama",
                        "confidence_note": (
                            f"Generated locally by {self.settings.ollama_model} from "
                            f"{len(items)} retrieved memory record(s). This is not a "
                            "calibrated confidence score."
                        ),
                    }
            except OllamaError as exc:
                logger.info("Ollama answer unavailable, using retrieval fallback: %s", exc)
            except Exception:  # noqa: BLE001 - fall back rather than fail the request
                logger.exception("Unexpected local-model answer failure")

        return {
            "answer": self._fallback_answer(context),
            "answer_source": "retrieval_fallback",
            "confidence_note": (
                f"Retrieval-based answer assembled from {len(items)} stored "
                "memory record(s); the local language model was not used. "
                "Similarity measures relevance, not truth or contradiction."
            ),
        }
