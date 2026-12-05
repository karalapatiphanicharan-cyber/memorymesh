"""Conversation message persistence and hydration.

Messages store a compact record; proposal and citation detail is attached when
read so an edited or approved proposal is always shown in its current state
instead of a stale copy.
"""

from __future__ import annotations

from typing import Any

from pymongo.database import Database as MongoDatabase

from app.conversations.conversation_repository import ConversationRepository
from app.models.conversation import MessageRole
from app.utils.object_id import new_id, utcnow


class MessageService:
    def __init__(
        self,
        database: MongoDatabase,
        repository: ConversationRepository,
    ) -> None:
        self.database = database
        self.repository = repository

    def create_user_message(
        self,
        conversation_id: str,
        content: str,
        *,
        client_message_id: str | None = None,
    ) -> dict[str, Any]:
        now = utcnow()
        document = {
            "message_id": new_id("msg"),
            "conversation_id": conversation_id,
            "role": MessageRole.USER.value,
            "content": content,
            "created_at": now,
            "sequence": self.repository.next_sequence(conversation_id),
            "response_status": "ok",
            "intent": None,
            "citations": [],
            "proposal_ids": [],
            "client_message_id": client_message_id,
            "reply_to_message_id": None,
            "metadata": {},
        }
        self.repository.add_message(document)
        self.repository.touch(
            conversation_id, increment_messages=1, last_message_at=now
        )
        return document

    def create_assistant_message(
        self,
        conversation_id: str,
        content: str,
        *,
        reply_to_message_id: str,
        intent: str,
        citations: list[dict[str, Any]] | None = None,
        proposal_ids: list[str] | None = None,
        response_status: str = "ok",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = utcnow()
        document = {
            "message_id": new_id("msg"),
            "conversation_id": conversation_id,
            "role": MessageRole.ASSISTANT.value,
            "content": content,
            "created_at": now,
            "sequence": self.repository.next_sequence(conversation_id),
            "response_status": response_status,
            "intent": intent,
            "citations": citations or [],
            "proposal_ids": proposal_ids or [],
            "client_message_id": None,
            "reply_to_message_id": reply_to_message_id,
            "metadata": metadata or {},
        }
        self.repository.add_message(document)
        self.repository.touch(
            conversation_id, increment_messages=1, last_message_at=now
        )
        return document

    def hydrate(self, message: dict[str, Any]) -> dict[str, Any]:
        hydrated = dict(message)
        hydrated.pop("_id", None)
        proposal_ids = hydrated.pop("proposal_ids", []) or []
        proposals = self.repository.proposals_for(proposal_ids)
        hydrated["memory_proposals"] = [
            proposals[proposal_id]
            for proposal_id in proposal_ids
            if proposal_id in proposals
        ]
        hydrated.setdefault("metadata", {})
        hydrated.setdefault("citations", [])
        hydrated.setdefault("intent", None)
        hydrated.setdefault("response_status", "ok")
        return hydrated

    def history(
        self,
        conversation_id: str,
        *,
        page: int = 1,
        limit: int = 50,
    ) -> tuple[list[dict[str, Any]], int]:
        skip = (page - 1) * limit
        messages, total = self.repository.list_messages(
            conversation_id, skip=skip, limit=limit, ascending=True
        )
        return [self.hydrate(message) for message in messages], total
