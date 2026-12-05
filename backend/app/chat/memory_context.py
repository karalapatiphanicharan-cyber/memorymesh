"""Conversation-to-memory lookups built on the Phase 6 retrieval service.

This module never searches embeddings itself. It calls the existing
``RetrievalService`` so there is exactly one semantic search implementation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pymongo.database import Database as MongoDatabase

from app.config import Settings, get_settings
from app.models.memory import MemoryStatus
from app.retrieval.query_parser import TemporalMode
from app.schemas.retrieval import RetrievalSearchRequest
from app.services.retrieval_service import RetrievalService
from app.utils.exceptions import AppError


@dataclass
class RelatedContext:
    results: list[dict[str, Any]] = field(default_factory=list)
    unavailable: bool = False
    note: str | None = None


@dataclass
class DeletionTarget:
    memory: dict[str, Any] | None
    candidates: list[dict[str, Any]] = field(default_factory=list)
    ambiguous: bool = False
    reason: str | None = None


class ChatMemoryContext:
    def __init__(
        self,
        database: MongoDatabase,
        retrieval: RetrievalService,
        settings: Settings | None = None,
    ) -> None:
        self.database = database
        self.retrieval = retrieval
        self.settings = settings or get_settings()

    def related(self, text: str) -> RelatedContext:
        """Semantic related memories for a new statement. Never mandatory."""
        try:
            response = self.retrieval.search(
                RetrievalSearchRequest(
                    query=text[:500],
                    top_k=self.settings.chat_related_top_k,
                    temporal_mode=TemporalMode.ALL,
                )
            )
        except AppError as exc:
            return RelatedContext(unavailable=True, note=exc.message)
        return RelatedContext(results=response.get("results", []))

    def identify_deletion_target(self, text: str) -> DeletionTarget:
        """Find exactly one memory before proposing a deletion.

        Deletion is sensitive: a weak or competing match returns a clarification
        instead of a target. The threshold is intentionally stricter than the
        general retrieval floor.
        """
        try:
            response = self.retrieval.search(
                RetrievalSearchRequest(
                    query=text[:500],
                    top_k=5,
                    temporal_mode=TemporalMode.ALL,
                    status=MemoryStatus.CURRENT,
                    min_similarity=self.settings.chat_delete_min_similarity,
                )
            )
        except AppError as exc:
            return DeletionTarget(
                memory=None,
                reason=(
                    "I can only delete a memory after looking it up semantically, and "
                    f"retrieval is currently unavailable ({exc.message}). Nothing was deleted."
                ),
            )

        results = response.get("results", [])
        if not results:
            return DeletionTarget(
                memory=None,
                reason=(
                    "I couldn't find a stored memory that clearly matches that. "
                    "Could you name the attribute and value, for example "
                    "\"the university memory\"?"
                ),
            )

        top = results[0]
        second = results[1] if len(results) > 1 else None
        if second and (second.get("similarity_score") or 0) >= (
            (top.get("similarity_score") or 0) - 0.06
        ):
            return DeletionTarget(
                memory=None,
                candidates=results[:3],
                ambiguous=True,
                reason=(
                    "More than one stored memory matches that request, so I won't "
                    "guess. Tell me which one you mean."
                ),
            )
        return DeletionTarget(memory=top, candidates=results[:3])
