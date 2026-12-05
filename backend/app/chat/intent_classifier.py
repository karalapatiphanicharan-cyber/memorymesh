"""Lightweight intent classification for chat turns.

Deterministic rules run first and are authoritative for destructive actions
(DELETE never depends on a model). The configured local model is only asked to
disambiguate an otherwise UNKNOWN turn, and its answer is validated against the
fixed label set.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from app.models.conversation import IntentType

logger = logging.getLogger(__name__)

_DELETE = re.compile(
    r"\b(?:forget|delete|remove|erase|discard|drop)\b"
    r"(?:[\s\S]{0,40}?\b(?:memory|memories|fact|facts|record|records|detail|details|"
    r"project|skill|university|job|location|preference|goal|profile)\b|"
    r"\s+(?:my|about me|everything|all)\b)",
    re.IGNORECASE,
)
_UPDATE = re.compile(
    r"\b(?:no longer|not anymore|changed my|change my|switch(?:ed)? my|"
    r"update my|correct my|i meant|correction|actually,? i|instead of|"
    r"used to be|now it is|now i am|now i'm)\b",
    re.IGNORECASE,
)
_ASK = re.compile(
    r"^\s*(?:what|where|which|who|when|why|how|do i|did i|am i|have i|"
    r"is my|are my|tell me about my|remind me)\b",
    re.IGNORECASE,
)
_PERSONAL_REFERENCE = re.compile(
    r"\b(i|me|my|mine|myself|i'm|i've)\b", re.IGNORECASE
)
_MEMORY_TOPIC = re.compile(
    r"\b(university|college|school|degree|study|studying|education|work|job|"
    r"employer|company|live|living|city|location|project|skill|language|"
    r"framework|tool|technology|preference|goal|interest|hobby|name|age|"
    r"birthday|remember|memory|memories|stored)\b",
    re.IGNORECASE,
)
_ADD = re.compile(
    r"\b(?:i am|i'm|i've|i study|i studied|i work|i worked|i know|i live|i moved|"
    r"i use|i prefer|i like|i love|i enjoy|i started|i have|i hold|i joined|"
    r"i recently|i currently|i just|i have been|"
    r"i'm building|i am building|i'm learning|i am learning|i am pursuing|"
    r"i'm pursuing|my name is|my goal is|i want to|i plan to|i am interested|"
    r"i'm interested)\b",
    re.IGNORECASE,
)
_GENERAL = re.compile(
    r"^\s*(?:hi|hello|hey|thanks|thank you|good morning|good evening|"
    r"how are you|tell me a joke|what can you do|help)\b",
    re.IGNORECASE,
)
_ACK = re.compile(
    r"^\s*(?:yes|yeah|yep|no|nope|sure|ok|okay|please do|go ahead|that one|"
    r"the first one|the second one)\b",
    re.IGNORECASE,
)

_LLM_LABELS = {intent.value for intent in IntentType}


@dataclass(frozen=True)
class IntentResult:
    intent: IntentType
    confidence: float
    reason: str
    destructive: bool = False

    @property
    def is_memory_write(self) -> bool:
        return self.intent in {IntentType.ADD_MEMORY, IntentType.UPDATE_MEMORY}


class IntentClassifier:
    def __init__(self, client=None, *, llm_enabled: bool = True) -> None:
        self.client = client
        self.llm_enabled = llm_enabled

    @staticmethod
    def _question_intent(text: str) -> IntentResult:
        if text.rstrip().endswith("?"):
            return IntentResult(IntentType.ASK_MEMORY, 0.9, "question mark")
        return IntentResult(IntentType.ASK_MEMORY, 0.8, "interrogative opening")

    def classify(
        self,
        text: str,
        *,
        expecting_clarification: bool = False,
        use_llm: bool = True,
    ) -> IntentResult:
        stripped = (text or "").strip()
        if not stripped:
            return IntentResult(IntentType.UNKNOWN, 1.0, "empty message")

        # Destructive language is never delegated to a model.
        if _DELETE.search(stripped):
            return IntentResult(
                IntentType.DELETE_MEMORY,
                0.95,
                "explicit delete/forget wording",
                destructive=True,
            )

        if expecting_clarification and (_ACK.search(stripped) or len(stripped.split()) <= 8):
            return IntentResult(
                IntentType.CLARIFICATION, 0.85, "answer to a pending clarification"
            )

        if _UPDATE.search(stripped):
            return IntentResult(
                IntentType.UPDATE_MEMORY, 0.85, "correction/change wording"
            )

        if _ASK.search(stripped) or stripped.endswith("?"):
            personal = bool(_PERSONAL_REFERENCE.search(stripped)) or bool(
                _MEMORY_TOPIC.search(stripped)
            )
            if personal:
                return self._question_intent(stripped)
            return IntentResult(
                IntentType.GENERAL_CONVERSATION,
                0.7,
                "general question with no personal-memory reference",
            )

        if _ADD.search(stripped):
            return IntentResult(
                IntentType.ADD_MEMORY, 0.8, "first-person fact statement"
            )

        if _GENERAL.search(stripped):
            return IntentResult(
                IntentType.GENERAL_CONVERSATION, 0.9, "greeting or general request"
            )

        # A first-person statement about a personal-memory topic is a candidate
        # fact even when the verb is outside the explicit pattern list.
        if _PERSONAL_REFERENCE.search(stripped) and _MEMORY_TOPIC.search(stripped):
            return IntentResult(
                IntentType.ADD_MEMORY, 0.65, "first-person statement about a memory topic"
            )

        if self.llm_enabled and use_llm and self.client is not None:
            enhanced = self._classify_with_llm(stripped)
            if enhanced is not None:
                return enhanced

        return IntentResult(
            IntentType.UNKNOWN, 0.4, "no deterministic rule matched"
        )

    # ------------------------------------------------------------------- optional
    def _classify_with_llm(self, text: str) -> IntentResult | None:
        try:
            status = self.client.status()
            if not (status.reachable and status.model_installed):
                return None
            prompt = (
                "Classify the user's message into exactly one label: "
                "ASK_MEMORY, ADD_MEMORY, UPDATE_MEMORY, DELETE_MEMORY, "
                "GENERAL_CONVERSATION, CLARIFICATION, UNKNOWN.\n"
                "Reply with the label only.\n\n"
                f"Message: {text}\n\nLabel:"
            )
            raw = self.client.complete(prompt, num_predict=8)
            label = raw.strip().upper().split()[0] if raw.strip() else ""
            label = label.strip(" .,:;\"'")
            if label in _LLM_LABELS:
                intent = IntentType(label)
                # A model may never promote a message to a destructive action.
                if intent is IntentType.DELETE_MEMORY:
                    return None
                return IntentResult(
                    intent, 0.55, "local model disambiguation of an unclear turn"
                )
        except Exception as exc:  # noqa: BLE001 - optional enhancement only
            logger.info("Intent model disambiguation unavailable: %s", exc)
        return None
