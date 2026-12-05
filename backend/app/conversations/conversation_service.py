"""Conversation lifecycle: create, list, read, rename, archive, delete.

Conversation history is deliberately independent of long-term memory. Deleting
a conversation removes its messages only; stored memories, their history and
their audit events are untouched.
"""

from __future__ import annotations

import re
from typing import Any

from pymongo.database import Database as MongoDatabase

from app.conversations.conversation_repository import ConversationRepository
from app.conversations.message_service import MessageService
from app.models.conversation import ConversationStatus, MessageRole
from app.schemas.conversation import ConversationCreate, ConversationUpdate
from app.utils.exceptions import NotFoundError
from app.utils.pagination import Pagination

DEFAULT_TITLE = "New conversation"
_TITLE_STRIP = re.compile(r"\s+")


def generate_title(text: str, max_length: int = 64) -> str:
    """Turn the first meaningful user message into a short conversation title.

    This is a deterministic truncation, not a generated summary: it never adds
    words the user did not type.
    """
    cleaned = _TITLE_STRIP.sub(" ", (text or "").strip())
    cleaned = cleaned.strip(" \"'`.,!?;:")
    if not cleaned:
        return DEFAULT_TITLE
    if len(cleaned) <= max_length:
        return cleaned[0].upper() + cleaned[1:]
    truncated = cleaned[:max_length].rsplit(" ", 1)[0].rstrip(" ,.;:")
    return (truncated[0].upper() + truncated[1:]) if truncated else DEFAULT_TITLE


class ConversationService:
    def __init__(
        self,
        database: MongoDatabase,
        repository: ConversationRepository | None = None,
        messages: MessageService | None = None,
    ) -> None:
        self.database = database
        self.repository = repository or ConversationRepository(database)
        self.messages = messages or MessageService(database, self.repository)

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _not_found(conversation_id: str) -> NotFoundError:
        return NotFoundError(
            f"Conversation '{conversation_id}' was not found",
            code="CONVERSATION_NOT_FOUND",
        )

    def serialize(self, document: dict[str, Any]) -> dict[str, Any]:
        payload = dict(document)
        payload.setdefault("metadata", {})
        payload.setdefault("status", ConversationStatus.ACTIVE.value)
        payload["last_message_preview"] = self.repository.last_message_preview(
            document["conversation_id"]
        )
        return payload

    # ----------------------------------------------------------------- commands
    def create(self, payload: ConversationCreate | None = None) -> dict[str, Any]:
        title = (payload.title if payload and payload.title else DEFAULT_TITLE).strip()
        document = self.repository.create(title=title or DEFAULT_TITLE)
        return self.serialize(document)

    def get(self, conversation_id: str) -> dict[str, Any]:
        document = self.repository.find(conversation_id)
        if document is None:
            raise self._not_found(conversation_id)
        return self.serialize(document)

    def require_active(self, conversation_id: str) -> dict[str, Any]:
        document = self.get(conversation_id)
        if document.get("status") == ConversationStatus.ARCHIVED.value:
            raise NotFoundError(
                f"Conversation '{conversation_id}' is archived and cannot accept messages",
                code="CONVERSATION_ARCHIVED",
            )
        return document

    def list(
        self,
        pagination: Pagination,
        *,
        status: str | None = None,
        search: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        documents, total = self.repository.list(
            skip=pagination.skip,
            limit=pagination.limit,
            status=status,
            search=search,
        )
        return [self.serialize(document) for document in documents], total

    def update(self, conversation_id: str, payload: ConversationUpdate) -> dict[str, Any]:
        self.get(conversation_id)
        changes = payload.model_dump(exclude_unset=True)
        if "status" in changes and changes["status"] is not None:
            changes["status"] = ConversationStatus(changes["status"]).value
        document = self.repository.update(conversation_id, changes)
        if document is None:  # pragma: no cover - race with deletion
            raise self._not_found(conversation_id)
        return self.serialize(document)

    def delete(self, conversation_id: str) -> dict[str, Any]:
        self.get(conversation_id)
        self.repository.delete(conversation_id)
        return {
            "success": True,
            "message": (
                "Conversation and its messages were deleted. Stored long-term "
                "memories, their history and audit events were not affected."
            ),
            "id": conversation_id,
        }

    # ------------------------------------------------------------------ messages
    def history(
        self,
        conversation_id: str,
        *,
        page: int = 1,
        limit: int = 50,
    ) -> dict[str, Any]:
        conversation = self.get(conversation_id)
        items, total = self.messages.history(
            conversation_id, page=page, limit=limit
        )
        pages = -(-total // limit) if limit else 0
        return {
            "conversation": conversation,
            "items": items,
            "total": total,
            "page": page,
            "limit": limit,
            "pages": pages,
        }

    # ------------------------------------------------------------------ metadata
    def record_user_turn(
        self,
        conversation_id: str,
        text: str,
        *,
        client_message_id: str | None = None,
    ) -> dict[str, Any]:
        """Store the user turn and name the conversation after its first one."""
        conversation = self.get(conversation_id)
        message = self.messages.create_user_message(
            conversation_id, text, client_message_id=client_message_id
        )
        if conversation.get("title") in {DEFAULT_TITLE, "", None}:
            self.repository.touch(
                conversation_id, title=generate_title(text)
            )
        return message

    def store_assistant_turn(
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
        message = self.messages.create_assistant_message(
            conversation_id,
            content,
            reply_to_message_id=reply_to_message_id,
            intent=intent,
            citations=citations,
            proposal_ids=proposal_ids,
            response_status=response_status,
            metadata=metadata,
        )
        return self.messages.hydrate(message)

    def set_pending_clarification(
        self, conversation_id: str, pending: dict[str, Any] | None
    ) -> None:
        conversation = self.repository.find(conversation_id)
        metadata = dict((conversation or {}).get("metadata") or {})
        if pending:
            metadata["pending_clarification"] = pending
        else:
            metadata.pop("pending_clarification", None)
        self.repository.set_metadata(conversation_id, metadata)

    def message_count(self, conversation_id: str) -> int:
        return int(self.get(conversation_id).get("message_count", 0))

    @staticmethod
    def user_role() -> str:
        return MessageRole.USER.value
