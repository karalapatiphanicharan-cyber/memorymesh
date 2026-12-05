"""MongoDB access for conversations, messages and Phase 7 proposals.

Routes never touch these collections directly; this repository is the only
place that knows their document shape. Deleting a conversation removes its
messages but never touches ``memories``.
"""

from __future__ import annotations

from typing import Any

from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.database import Database as MongoDatabase

from app.database.collections import (
    CONVERSATIONS,
    CONVERSATION_MESSAGES,
    MEMORY_PROPOSALS,
)
from app.models.conversation import ConversationStatus, ProposalStatus
from app.utils.object_id import new_id, utcnow
from app.utils.serializers import strip_object_id


class ConversationRepository:
    def __init__(self, database: MongoDatabase) -> None:
        self.database = database
        self.conversations = database[CONVERSATIONS]
        self.messages = database[CONVERSATION_MESSAGES]
        self.proposals = database[MEMORY_PROPOSALS]

    # --------------------------------------------------------------- conversations
    def create(self, *, title: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        now = utcnow()
        document = {
            "conversation_id": new_id("conv"),
            "title": title,
            "created_at": now,
            "updated_at": now,
            "last_message_at": None,
            "message_count": 0,
            "status": ConversationStatus.ACTIVE.value,
            "metadata": metadata or {},
        }
        self.conversations.insert_one(document)
        return strip_object_id(document)

    def find(self, conversation_id: str) -> dict[str, Any] | None:
        document = self.conversations.find_one({"conversation_id": conversation_id})
        return strip_object_id(document) if document else None

    def list(
        self,
        *,
        skip: int,
        limit: int,
        status: str | None = None,
        search: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if status:
            query["status"] = status
        if search:
            query["title"] = {"$regex": search.strip(), "$options": "i"}
        total = self.conversations.count_documents(query)
        cursor = (
            self.conversations.find(query)
            .sort("updated_at", DESCENDING)
            .skip(skip)
            .limit(limit)
        )
        return [strip_object_id(document) for document in cursor], total

    def update(self, conversation_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
        changes = {**changes, "updated_at": utcnow()}
        document = self.conversations.find_one_and_update(
            {"conversation_id": conversation_id},
            {"$set": changes},
            return_document=ReturnDocument.AFTER,
        )
        return strip_object_id(document) if document else None

    def delete(self, conversation_id: str) -> bool:
        result = self.conversations.delete_one({"conversation_id": conversation_id})
        self.messages.delete_many({"conversation_id": conversation_id})
        # Proposals are retained as audit records; they reference the candidate
        # and memory rather than duplicating either.
        return bool(result.deleted_count)

    def touch(
        self,
        conversation_id: str,
        *,
        increment_messages: int = 0,
        last_message_at=None,
        title: str | None = None,
    ) -> None:
        now = utcnow()
        update: dict[str, Any] = {"$set": {"updated_at": now}}
        if last_message_at is not None:
            update["$set"]["last_message_at"] = last_message_at
        if title is not None:
            update["$set"]["title"] = title
        if increment_messages:
            update["$inc"] = {"message_count": increment_messages}
        self.conversations.update_one({"conversation_id": conversation_id}, update)

    def set_metadata(self, conversation_id: str, metadata: dict[str, Any]) -> None:
        self.conversations.update_one(
            {"conversation_id": conversation_id},
            {"$set": {"metadata": metadata, "updated_at": utcnow()}},
        )

    # -------------------------------------------------------------------- messages
    def next_sequence(self, conversation_id: str) -> int:
        latest = (
            self.messages.find({"conversation_id": conversation_id})
            .sort("sequence", DESCENDING)
            .limit(1)
        )
        document = next(iter(latest), None)
        return int((document or {}).get("sequence", 0)) + 1

    def add_message(self, document: dict[str, Any]) -> dict[str, Any]:
        self.messages.insert_one(document)
        return strip_object_id(document)

    def find_message_by_client_id(
        self, conversation_id: str, client_message_id: str
    ) -> dict[str, Any] | None:
        document = self.messages.find_one(
            {
                "conversation_id": conversation_id,
                "client_message_id": client_message_id,
                "role": "user",
            }
        )
        return strip_object_id(document) if document else None

    def assistant_reply_to(self, conversation_id: str, user_message_id: str) -> dict[str, Any] | None:
        document = self.messages.find_one(
            {
                "conversation_id": conversation_id,
                "reply_to_message_id": user_message_id,
                "role": "assistant",
            }
        )
        return strip_object_id(document) if document else None

    def list_messages(
        self,
        conversation_id: str,
        *,
        skip: int,
        limit: int,
        ascending: bool = True,
    ) -> tuple[list[dict[str, Any]], int]:
        query = {"conversation_id": conversation_id}
        total = self.messages.count_documents(query)
        cursor = (
            self.messages.find(query)
            .sort("sequence", ASCENDING if ascending else DESCENDING)
            .skip(skip)
            .limit(limit)
        )
        return [strip_object_id(document) for document in cursor], total

    def recent_messages(self, conversation_id: str, limit: int) -> list[dict[str, Any]]:
        cursor = (
            self.messages.find({"conversation_id": conversation_id})
            .sort("sequence", DESCENDING)
            .limit(limit)
        )
        return [strip_object_id(document) for document in reversed(list(cursor))]

    def last_message_preview(self, conversation_id: str) -> str | None:
        document = (
            self.messages.find({"conversation_id": conversation_id})
            .sort("sequence", DESCENDING)
            .limit(1)
        )
        message = next(iter(document), None)
        if not message:
            return None
        return str(message.get("content", ""))[:140]

    # ------------------------------------------------------------------- proposals
    def add_proposal(self, document: dict[str, Any]) -> dict[str, Any]:
        self.proposals.insert_one(document)
        return strip_object_id(document)

    def get_proposal(self, proposal_id: str) -> dict[str, Any] | None:
        document = self.proposals.find_one({"proposal_id": proposal_id})
        return strip_object_id(document) if document else None

    def update_proposal(self, proposal_id: str, changes: dict[str, Any]) -> dict[str, Any] | None:
        document = self.proposals.find_one_and_update(
            {"proposal_id": proposal_id},
            {"$set": {**changes, "updated_at": utcnow()}},
            return_document=ReturnDocument.AFTER,
        )
        return strip_object_id(document) if document else None

    def proposals_for(self, proposal_ids: list[str]) -> dict[str, dict[str, Any]]:
        if not proposal_ids:
            return {}
        cursor = self.proposals.find({"proposal_id": {"$in": proposal_ids}})
        return {str(document["proposal_id"]): strip_object_id(document) for document in cursor}

    def list_proposals(
        self, conversation_id: str, *, status: str | None = None
    ) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"conversation_id": conversation_id}
        if status:
            query["status"] = status
        return [
            strip_object_id(document)
            for document in self.proposals.find(query).sort("created_at", ASCENDING)
        ]

    def pending_proposals(self, conversation_id: str) -> list[dict[str, Any]]:
        return self.list_proposals(
            conversation_id, status=ProposalStatus.PENDING.value
        )
