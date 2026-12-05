"""Read-side conversation context for the API and the chat pipeline.

This service composes the conversation repository and the retrieval service so a
caller can obtain a bounded conversation window plus the memories that were
actually cited, without giving chat code direct database access.
"""

from __future__ import annotations

from typing import Any

from pymongo.database import Database as MongoDatabase

from app.conversations.context_manager import ContextManager, ConversationContext
from app.conversations.conversation_repository import ConversationRepository


class ConversationContextService:
    def __init__(self, database: MongoDatabase) -> None:
        self.database = database
        self.repository = ConversationRepository(database)
        self.context = ContextManager(self.repository)

    def window(self, conversation_id: str) -> ConversationContext:
        return self.context.build(conversation_id)

    def cited_memories(
        self, conversation_id: str, *, limit_messages: int = 20
    ) -> list[dict[str, Any]]:
        """Distinct memories cited in the recent assistant turns."""
        messages, _ = self.repository.list_messages(
            conversation_id, skip=0, limit=limit_messages, ascending=False
        )
        seen: set[str] = set()
        citations: list[dict[str, Any]] = []
        for message in messages:
            for citation in message.get("citations") or []:
                memory_id = citation.get("memory_id")
                if memory_id and memory_id not in seen:
                    seen.add(memory_id)
                    citations.append(citation)
        return citations
