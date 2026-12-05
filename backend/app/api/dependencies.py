"""Dependency injection: one database handle and one service graph per request."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from fastapi import Depends
from pymongo.database import Database as MongoDatabase

from app.chat.chat_service import ChatService
from app.chat.intent_classifier import IntentClassifier
from app.chat.memory_context import ChatMemoryContext
from app.chat.memory_proposal_service import MemoryProposalService
from app.chat.response_generator import ResponseGenerator
from app.conversations.context_manager import ContextManager
from app.conversations.conversation_repository import ConversationRepository
from app.conversations.conversation_service import ConversationService
from app.conversations.message_service import MessageService
from app.database.connection import database
from app.extraction.extractor import ExtractionEngine
from app.embeddings.embedding_service import EmbeddingService
from app.graph.graph_service import RelatedMemoryService
from app.services.analytics_service import AnalyticsService
from app.services.candidate_service import CandidateService
from app.services.conflict_service import ConflictService
from app.services.embedding_sync_service import EmbeddingSyncService
from app.services.event_service import EventService
from app.services.extraction_service import ExtractionService
from app.services.graph_service import GraphService
from app.services.history_service import HistoryService
from app.services.memory_service import MemoryService
from app.services.reasoning_service import ReasoningService
from app.services.relation_service import RelationService
from app.services.retrieval_service import RetrievalService
from app.services.conversation_context_service import ConversationContextService


def get_db() -> MongoDatabase:
    """Return the Mongo database or raise a 503 application error."""
    return database.database


@dataclass
class Services:
    memories: MemoryService
    history: HistoryService
    events: EventService
    relations: RelationService
    conflicts: ConflictService
    candidates: CandidateService
    reasoning: ReasoningService
    graph: GraphService
    related: RelatedMemoryService
    embeddings: EmbeddingService
    retrieval: RetrievalService
    analytics: AnalyticsService
    conversations: ConversationService
    proposals: MemoryProposalService
    chat: ChatService
    conversation_context: ConversationContextService


def get_services(db: MongoDatabase = Depends(get_db)) -> Services:
    events = EventService(db)
    history = HistoryService(db)
    embeddings = EmbeddingService(db)
    sync = EmbeddingSyncService(db, embeddings)
    memories = MemoryService(db, events, history, embeddings=sync)
    relations = RelationService(db)
    conflicts = ConflictService(db, memories, history, events, relations)
    candidates = CandidateService(db, memories, events)
    reasoning = ReasoningService(db, embedding_sync=sync)
    retrieval = RetrievalService(db, embeddings=embeddings)

    # Phase 7: one conversation repository/message service is shared by the CRUD
    # service and the chat pipeline so both see the same ordering and proposals.
    conversation_repository = ConversationRepository(db)
    message_service = MessageService(db, conversation_repository)
    conversations = ConversationService(db, conversation_repository, message_service)
    proposals = MemoryProposalService(db, candidates, reasoning, memories)
    memory_context = ChatMemoryContext(db, retrieval)
    chat = ChatService(
        db,
        conversations=conversations,
        repository=conversation_repository,
        messages=message_service,
        context=ContextManager(conversation_repository),
        proposals=proposals,
        memory_context=memory_context,
        responses=ResponseGenerator(retrieval),
        extraction=get_extraction_engine(),
        intent=IntentClassifier(get_extraction_engine().client),
    )

    return Services(
        memories=memories,
        history=history,
        events=events,
        relations=relations,
        conflicts=conflicts,
        candidates=candidates,
        reasoning=reasoning,
        graph=GraphService(db, embeddings=embeddings),
        related=RelatedMemoryService(db, embeddings=embeddings),
        embeddings=embeddings,
        retrieval=retrieval,
        analytics=AnalyticsService(db),
        conversations=conversations,
        proposals=proposals,
        chat=chat,
        conversation_context=ConversationContextService(db),
    )


@lru_cache
def get_extraction_engine() -> ExtractionEngine:
    """One engine (and Ollama status cache) per process."""
    return ExtractionEngine()


def get_extraction_service() -> ExtractionService:
    return ExtractionService(get_extraction_engine())
