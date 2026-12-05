"""Conversational turn orchestration for Phase 7.

Pipeline: validate conversation → persist user turn → bounded context → intent →
Phase 6 retrieval or Phase 4 extraction → Phase 5 analysis (proposals only) →
respond with citations/proposals → persist assistant turn.

A chat message never becomes a permanent memory automatically. The only writes
are proposal creation (candidates + analysis) and an explicit approval call.
"""

from __future__ import annotations

import logging
from typing import Any

from pymongo.database import Database as MongoDatabase

from app.chat.citation_builder import build_citations
from app.chat.intent_classifier import IntentClassifier, IntentResult
from app.chat.memory_context import ChatMemoryContext
from app.chat.memory_proposal_service import MemoryProposalService
from app.chat.response_generator import ResponseGenerator
from app.config import Settings, get_settings
from app.conversations.context_manager import ContextManager, ConversationContext
from app.conversations.conversation_repository import ConversationRepository
from app.conversations.conversation_service import ConversationService
from app.conversations.message_service import MessageService
from app.extraction.extractor import ExtractionEngine
from app.models.conversation import IntentType, ProposalKind
from app.schemas.chat import ChatMessageRequest, ChatTurnResponse
from app.utils.exceptions import AppError
from app.utils.object_id import new_id

logger = logging.getLogger(__name__)


class ChatService:
    def __init__(
        self,
        database: MongoDatabase,
        *,
        conversations: ConversationService,
        repository: ConversationRepository,
        messages: MessageService,
        context: ContextManager,
        proposals: MemoryProposalService,
        memory_context: ChatMemoryContext,
        responses: ResponseGenerator,
        extraction: ExtractionEngine,
        intent: IntentClassifier | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.database = database
        self.conversations = conversations
        self.repository = repository
        self.messages = messages
        self.context = context
        self.proposals = proposals
        self.memory_context = memory_context
        self.responses = responses
        self.extraction = extraction
        self.settings = settings or get_settings()
        self.intent = intent or IntentClassifier(
            extraction.client,
            llm_enabled=self.settings.chat_intent_llm_enabled,
        )

    # -------------------------------------------------------------------- public
    def handle(self, conversation_id: str, payload: ChatMessageRequest) -> dict[str, Any]:
        conversation = self.conversations.require_active(conversation_id)
        text = payload.message.strip()
        if len(text) > self.settings.chat_max_message_chars:
            text = text[: self.settings.chat_max_message_chars]

        # Duplicate submission of the same client turn returns the stored reply.
        if payload.client_message_id:
            existing = self.repository.find_message_by_client_id(
                conversation_id, payload.client_message_id
            )
            if existing:
                reply = self.repository.assistant_reply_to(
                    conversation_id, existing["message_id"]
                )
                if reply:
                    return self._replay(reply)

        user_message = self.conversations.record_user_turn(
            conversation_id, text, client_message_id=payload.client_message_id
        )
        context = self.context.build(conversation_id)
        pending = (conversation.get("metadata") or {}).get("pending_clarification") or {}

        intent = self.intent.classify(
            text,
            expecting_clarification=bool(pending),
            use_llm=payload.use_llm,
        )

        try:
            turn = self._dispatch(
                conversation_id=conversation_id,
                user_message=user_message,
                text=text,
                context=context,
                pending=pending,
                intent=intent,
                payload=payload,
            )
        except AppError as exc:
            # Keep the transcript coherent and factual about the failure.
            self.conversations.store_assistant_turn(
                conversation_id,
                f"I couldn't complete that request: {exc.message}",
                reply_to_message_id=user_message["message_id"],
                intent=intent.intent.value,
                response_status="error",
                metadata={"error_code": exc.code},
            )
            raise

        return turn

    # ----------------------------------------------------------------- dispatch
    def _dispatch(
        self,
        *,
        conversation_id: str,
        user_message: dict[str, Any],
        text: str,
        context: ConversationContext,
        pending: dict[str, Any],
        intent: IntentResult,
        payload: ChatMessageRequest,
    ) -> dict[str, Any]:
        # A short answer to our own clarification continues the previous request
        # instead of being treated as a brand-new turn.
        if intent.intent is IntentType.CLARIFICATION and pending:
            action = pending.get("action")
            original = str(pending.get("text") or "")
            if action == "delete":
                return self._handle_delete(
                    conversation_id=conversation_id,
                    user_message=user_message,
                    text=f"{original} {text}".strip(),
                    intent_name=IntentType.CLARIFICATION.value,
                )
            if action == "ask":
                return self._handle_ask(
                    conversation_id=conversation_id,
                    user_message=user_message,
                    text=text,
                    context=context,
                    query_override=f"{original} {text}".strip(),
                    intent_name=IntentType.CLARIFICATION.value,
                    payload=payload,
                )

        if intent.intent is IntentType.CLARIFICATION:
            return self._clarify(
                conversation_id=conversation_id,
                user_message=user_message,
                question=(
                    "I’m not sure which request that answers. Could you state the "
                    "question or the fact in a full sentence?"
                ),
                intent_name=IntentType.CLARIFICATION.value,
            )

        if intent.intent is IntentType.DELETE_MEMORY:
            return self._handle_delete(
                conversation_id=conversation_id,
                user_message=user_message,
                text=text,
                intent_name=intent.intent.value,
            )

        if intent.intent in {IntentType.ADD_MEMORY, IntentType.UPDATE_MEMORY}:
            return self._handle_memory_write(
                conversation_id=conversation_id,
                user_message=user_message,
                text=text,
                intent=intent,
            )

        if intent.intent is IntentType.ASK_MEMORY:
            return self._handle_ask(
                conversation_id=conversation_id,
                user_message=user_message,
                text=text,
                context=context,
                intent_name=intent.intent.value,
                payload=payload,
            )

        if intent.intent is IntentType.GENERAL_CONVERSATION:
            generated = self.responses.general(
                text,
                conversation_context=context.transcript,
                use_llm=payload.use_llm,
            )
            return self._save(
                conversation_id=conversation_id,
                user_message=user_message,
                content=generated["answer"],
                intent_name=intent.intent.value,
                metadata={"answer_source": generated["answer_source"]},
            )

        return self._clarify(
            conversation_id=conversation_id,
            user_message=user_message,
            question=(
                "I’m not sure what you’d like me to do. I can answer questions from "
                "your stored memories, review a new fact you share, or delete a "
                "memory you name explicitly."
            ),
            intent_name=IntentType.UNKNOWN.value,
        )

    # --------------------------------------------------------------------- ask
    def _handle_ask(
        self,
        *,
        conversation_id: str,
        user_message: dict[str, Any],
        text: str,
        context: ConversationContext,
        payload: ChatMessageRequest,
        query_override: str | None = None,
        intent_name: str = IntentType.ASK_MEMORY.value,
    ) -> dict[str, Any]:
        query, needs_clarification, question = self.context.resolve_retrieval_query(
            query_override or text, context
        )
        if needs_clarification and question:
            self.conversations.set_pending_clarification(
                conversation_id, {"action": "ask", "text": text, "question": question}
            )
            return self._save(
                conversation_id=conversation_id,
                user_message=user_message,
                content=question,
                intent_name=intent_name,
                metadata={"requires_clarification": True, "clarification_question": question},
                requires_clarification=True,
            )

        answer = self.responses.memory_answer(
            query,
            temporal_mode=payload.temporal_mode.value,
            use_llm=payload.use_llm,
            conversation_context=context.transcript,
        )
        citations = build_citations(answer.get("evidence") or [])
        self.conversations.set_pending_clarification(conversation_id, None)
        return self._save(
            conversation_id=conversation_id,
            user_message=user_message,
            content=answer.get("answer") or "",
            intent_name=intent_name,
            citations=citations,
            metadata={
                "answer_source": answer.get("answer_source"),
                "temporal_mode": answer.get("temporal_mode"),
                "memory_ids": answer.get("memory_ids") or [],
            },
        )

    # -------------------------------------------------------------- add / update
    def _handle_memory_write(
        self,
        *,
        conversation_id: str,
        user_message: dict[str, Any],
        text: str,
        intent: IntentResult,
    ) -> dict[str, Any]:
        result = self.extraction.extract(text, "user_input")
        kind = (
            ProposalKind.UPDATE
            if intent.intent is IntentType.UPDATE_MEMORY
            else ProposalKind.ADD
        )
        proposals = self.proposals.create_from_candidates(
            conversation_id=conversation_id,
            message_id=user_message["message_id"],
            candidates=result.candidates,
            kind=kind,
            related=self.memory_context.related(text).results,
        )
        content = self.responses.proposals_reply(proposals)
        self.conversations.set_pending_clarification(conversation_id, None)
        requires_confirmation = any(
            proposal.get("requires_confirmation")
            and proposal.get("status") == "pending"
            for proposal in proposals
        )
        return self._save(
            conversation_id=conversation_id,
            user_message=user_message,
            content=content,
            intent_name=intent.intent.value,
            proposals=proposals,
            metadata={
                "extraction_method": result.extraction_method.value,
                "candidate_count": len(result.candidates),
                "requires_confirmation": requires_confirmation,
            },
            requires_confirmation=requires_confirmation,
        )

    # ------------------------------------------------------------------- delete
    def _handle_delete(
        self,
        *,
        conversation_id: str,
        user_message: dict[str, Any],
        text: str,
        intent_name: str,
    ) -> dict[str, Any]:
        target = self.memory_context.identify_deletion_target(text)
        if target.memory is None:
            listing = ""
            if target.candidates:
                listing = " Matches: " + "; ".join(
                    f"{item.get('attribute')}: {item.get('value')}"
                    for item in target.candidates
                )
            question = f"{target.reason}{listing}"
            self.conversations.set_pending_clarification(
                conversation_id, {"action": "delete", "text": text, "question": question}
            )
            return self._save(
                conversation_id=conversation_id,
                user_message=user_message,
                content=question,
                intent_name=intent_name,
                metadata={"requires_clarification": True, "clarification_question": question},
                requires_clarification=True,
            )

        proposal = self.proposals.create_delete_proposal(
            conversation_id=conversation_id,
            message_id=user_message["message_id"],
            target=target.memory,
            request_text=text,
        )
        self.conversations.set_pending_clarification(conversation_id, None)
        return self._save(
            conversation_id=conversation_id,
            user_message=user_message,
            content=self.responses.deletion_reply(target.memory),
            intent_name=intent_name,
            proposals=[proposal],
            metadata={"requires_confirmation": True},
            requires_confirmation=True,
        )

    # ---------------------------------------------------------------- clarification
    def _clarify(
        self,
        *,
        conversation_id: str,
        user_message: dict[str, Any],
        question: str,
        intent_name: str,
    ) -> dict[str, Any]:
        self.conversations.set_pending_clarification(
            conversation_id, {"action": "unknown", "text": "", "question": question}
        )
        return self._save(
            conversation_id=conversation_id,
            user_message=user_message,
            content=question,
            intent_name=intent_name,
            metadata={"requires_clarification": True, "clarification_question": question},
            requires_clarification=True,
        )

    # ------------------------------------------------------------------ persistence
    def _save(
        self,
        *,
        conversation_id: str,
        user_message: dict[str, Any],
        content: str,
        intent_name: str,
        citations: list[dict[str, Any]] | None = None,
        proposals: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
        requires_confirmation: bool = False,
        requires_clarification: bool = False,
    ) -> dict[str, Any]:
        proposals = proposals or []
        stored = self.conversations.store_assistant_turn(
            conversation_id,
            content,
            reply_to_message_id=user_message["message_id"],
            intent=intent_name,
            citations=citations or [],
            proposal_ids=[item["proposal_id"] for item in proposals],
            metadata={
                **(metadata or {}),
                "requires_confirmation": requires_confirmation,
                "requires_clarification": requires_clarification,
            },
        )
        return {
            "conversation_id": conversation_id,
            "message_id": stored["message_id"],
            "user_message_id": user_message["message_id"],
            "response": content,
            "intent": intent_name,
            "citations": stored.get("citations") or [],
            "memory_proposals": stored.get("memory_proposals") or [],
            "requires_confirmation": requires_confirmation,
            "requires_clarification": requires_clarification,
            "clarification_question": (metadata or {}).get("clarification_question"),
            "answer_source": (metadata or {}).get("answer_source", "not_applicable"),
            "temporal_mode": (metadata or {}).get("temporal_mode"),
            "deduplicated": False,
        }

    @staticmethod
    def _replay(reply: dict[str, Any]) -> dict[str, Any]:
        metadata = reply.get("metadata") or {}
        return {
            "conversation_id": reply["conversation_id"],
            "message_id": reply["message_id"],
            "user_message_id": reply.get("reply_to_message_id") or "",
            "response": reply.get("content") or "",
            "intent": reply.get("intent") or IntentType.UNKNOWN.value,
            "citations": reply.get("citations") or [],
            "memory_proposals": reply.get("memory_proposals") or [],
            "requires_confirmation": bool(metadata.get("requires_confirmation")),
            "requires_clarification": bool(metadata.get("requires_clarification")),
            "clarification_question": metadata.get("clarification_question"),
            "answer_source": metadata.get("answer_source", "not_applicable"),
            "temporal_mode": metadata.get("temporal_mode"),
            "deduplicated": True,
        }
