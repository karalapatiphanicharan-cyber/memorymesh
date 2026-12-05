"""Bounded multi-turn context and conservative reference resolution.

Only a small recent window is ever used. Conversation text is context, never
evidence: personal facts still come exclusively from retrieved memories.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.config import Settings, get_settings
from app.conversations.conversation_repository import ConversationRepository

_ANAPHORA = re.compile(
    r"\b(there|that|this|these|those|it|its|them|they|he|she|his|her|"
    r"the same|the previous one|that one)\b",
    re.IGNORECASE,
)
_SHORT_FOLLOW_UP = re.compile(
    r"^(and|also|what about|how about|which|who|where|when|why|how)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ConversationContext:
    transcript: str
    recent_messages: list[dict[str, Any]]
    previous_user_message: str | None
    previous_assistant_message: str | None

    @property
    def has_history(self) -> bool:
        return bool(self.recent_messages)


class ContextManager:
    def __init__(
        self,
        repository: ConversationRepository,
        settings: Settings | None = None,
    ) -> None:
        self.repository = repository
        self.settings = settings or get_settings()

    def build(self, conversation_id: str) -> ConversationContext:
        messages = self.repository.recent_messages(
            conversation_id, self.settings.chat_context_messages + 1
        )
        # Exclude the user turn that is currently being answered.
        if messages and messages[-1].get("role") == "user":
            messages = messages[:-1]
        messages = messages[-self.settings.chat_context_messages :]

        lines: list[str] = []
        used = 0
        for message in reversed(messages):
            line = f"{message.get('role', 'user').title()}: {message.get('content', '')}"
            if used + len(line) > self.settings.chat_context_max_chars:
                break
            lines.append(line)
            used += len(line) + 1
        lines.reverse()

        previous_user = next(
            (
                str(message["content"])
                for message in reversed(messages)
                if message.get("role") == "user"
            ),
            None,
        )
        previous_assistant = next(
            (
                str(message["content"])
                for message in reversed(messages)
                if message.get("role") == "assistant"
            ),
            None,
        )
        return ConversationContext(
            transcript="\n".join(lines),
            recent_messages=messages,
            previous_user_message=previous_user,
            previous_assistant_message=previous_assistant,
        )

    def resolve_retrieval_query(
        self, text: str, context: ConversationContext
    ) -> tuple[str, bool, str | None]:
        """Return ``(query, needs_clarification, question)``.

        A pronoun-only or short follow-up inherits the previous user question so
        "Which degree am I pursuing there?" searches the same topic as the prior
        turn. With no history, an ambiguous reference is clarified instead of
        guessed.
        """
        stripped = text.strip()
        if not stripped:
            return stripped, True, "Could you say what you would like me to look up?"

        if not _ANAPHORA.search(stripped):
            return stripped, False, None

        if context.previous_user_message:
            combined = f"{context.previous_user_message}\nFollow-up: {stripped}"
            return combined[:500], False, None

        if _SHORT_FOLLOW_UP.search(stripped) or len(stripped.split()) <= 6:
            return (
                stripped,
                True,
                "I’m not sure what “there” or “that” refers to yet. "
                "Could you name the topic, for example the university, project or skill?",
            )
        return stripped, False, None

    @staticmethod
    def is_clarification_answer(
        conversation_metadata: dict[str, Any], text: str
    ) -> bool:
        pending = conversation_metadata.get("pending_clarification") or {}
        return bool(pending) and bool(text.strip())
