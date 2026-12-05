"""Conversation, message and memory-proposal vocabulary (Phase 7).

A conversation is chat context, never long-term memory. Proposals reference a
Phase 4 candidate and the Phase 5 analysis of that candidate; no proposal is
applied without an explicit human approval.
"""

from enum import Enum


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ConversationStatus(str, Enum):
    ACTIVE = "active"
    ARCHIVED = "archived"


class IntentType(str, Enum):
    ASK_MEMORY = "ASK_MEMORY"
    ADD_MEMORY = "ADD_MEMORY"
    UPDATE_MEMORY = "UPDATE_MEMORY"
    DELETE_MEMORY = "DELETE_MEMORY"
    GENERAL_CONVERSATION = "GENERAL_CONVERSATION"
    CLARIFICATION = "CLARIFICATION"
    UNKNOWN = "UNKNOWN"


class ProposalKind(str, Enum):
    ADD = "add"
    UPDATE = "update"
    DELETE = "delete"


class ProposalStatus(str, Enum):
    PENDING = "pending"
    DUPLICATE = "duplicate"
    APPROVED = "approved"
    REJECTED = "rejected"


MESSAGE_ROLES: tuple[str, ...] = tuple(role.value for role in MessageRole)
CONVERSATION_STATUSES: tuple[str, ...] = tuple(status.value for status in ConversationStatus)
INTENT_TYPES: tuple[str, ...] = tuple(intent.value for intent in IntentType)
PROPOSAL_STATUSES: tuple[str, ...] = tuple(status.value for status in ProposalStatus)
