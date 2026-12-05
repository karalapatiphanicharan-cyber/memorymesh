"""Semantic retrieval and evidence-backed answer orchestration."""

from __future__ import annotations

import logging
from typing import Any

from pymongo.database import Database as MongoDatabase

from app.config import Settings, get_settings
from app.database.collections import MEMORIES, MEMORY_EMBEDDINGS
from app.embeddings.embedding_service import EmbeddingService
from app.embeddings.index_manager import EmbeddingIndexManager
from app.embeddings.model import EmbeddingModelUnavailable
from app.retrieval.answer_service import AnswerService, NO_EVIDENCE_MESSAGE
from app.retrieval.context_builder import ContextBuilder
from app.retrieval.query_parser import parse_query
from app.retrieval.reranker import Reranker
from app.retrieval.semantic_search import EmbeddingDimensionError, SemanticSearch
from app.retrieval.temporal_filter import matches_temporal_mode
from app.schemas.retrieval import RetrievalAnswerRequest, RetrievalSearchRequest
from app.utils.exceptions import EmbeddingUnavailableError
from app.utils.serializers import strip_object_id

logger = logging.getLogger(__name__)


class RetrievalService:
    def __init__(
        self,
        database: MongoDatabase,
        *,
        embeddings: EmbeddingService | None = None,
        settings: Settings | None = None,
        answers: AnswerService | None = None,
    ) -> None:
        self.database = database
        self.memories = database[MEMORIES]
        self.settings = settings or get_settings()
        self.embeddings = embeddings or EmbeddingService(database, settings=self.settings)
        self.index = EmbeddingIndexManager(database)
        self.search_engine = SemanticSearch(self.index)
        self.reranker = Reranker()
        self.context = ContextBuilder(database, self.settings.retrieval_context_limit)
        self.answers = answers or AnswerService(self.settings)

    # ------------------------------------------------------------------ helpers
    def _memory_map(self) -> dict[str, dict[str, Any]]:
        return {
            str(document["memory_id"]): strip_object_id(document)
            for document in self.memories.find({})
            if document.get("memory_id")
        }

    def _embed(self, text: str):
        try:
            return self.embeddings.embed_query(text)
        except EmbeddingModelUnavailable as exc:
            raise EmbeddingUnavailableError(
                "Semantic retrieval is unavailable because the local embedding "
                "model could not be loaded.",
                details={"reason": str(exc)},
            ) from exc

    def _retrieve(
        self,
        *,
        text: str,
        top_k: int,
        category: str | None,
        status: str | None,
        temporal_mode: str | None,
        min_similarity: float | None,
        date_from,
        date_to,
        include_archived: bool,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        parsed = parse_query(
            text,
            category=category,
            temporal_mode=temporal_mode,
            date_from=date_from,
            date_to=date_to,
        )
        query_vector = self._embed(parsed.text)
        memories = self._memory_map()

        allowed: list[str] = []
        for memory_id, memory in memories.items():
            memory_status = memory.get("status")
            if memory_status == "archived" and not include_archived:
                continue
            if status and memory_status != status:
                continue
            if parsed.category and memory.get("category") != parsed.category:
                continue
            if not matches_temporal_mode(
                memory,
                parsed.temporal_mode,
                date_from=parsed.date_from,
                date_to=parsed.date_to,
            ):
                continue
            allowed.append(memory_id)

        threshold = max(
            0.0,
            min(
                1.0,
                self.settings.retrieval_min_similarity
                if min_similarity is None
                else min_similarity,
            ),
        )
        bounded_k = max(1, min(top_k, self.settings.retrieval_max_top_k))

        if not allowed:
            ranked = []
        else:
            try:
                candidates = self.search_engine.search(
                    query_vector,
                    memories,
                    allowed_ids=allowed,
                    threshold=threshold,
                    limit=min(50, bounded_k * 4),
                )
            except EmbeddingDimensionError as exc:
                raise EmbeddingUnavailableError(
                    "Stored embeddings do not match the current model. "
                    "Re-run POST /api/embeddings/backfill.",
                    code="EMBEDDING_DIMENSION_MISMATCH",
                    details={"reason": str(exc)},
                ) from exc
            ranked = self.reranker.rank(parsed, candidates)[:bounded_k]

        context = self.context.build(ranked)
        interpretation = parsed.as_dict()
        interpretation.update(
            {
                "top_k": bounded_k,
                "similarity_threshold": threshold,
                "status_filter": status,
                "include_archived": include_archived,
                "candidates_considered": len(allowed),
            }
        )
        metadata = {
            "temporal_mode": parsed.temporal_mode.value,
            "interpretation": interpretation,
            "embedding_model": self.embeddings.model_name,
            "embedding_dimension": self.index.dimension,
            "threshold": threshold,
            "context": context,
        }
        return metadata, {"items": context.get("items", [])}

    # ------------------------------------------------------------------- search
    def search(self, payload: RetrievalSearchRequest) -> dict[str, Any]:
        metadata, result = self._retrieve(
            text=payload.query,
            top_k=payload.top_k,
            category=payload.category.value if payload.category else None,
            status=payload.status.value if payload.status else None,
            temporal_mode=payload.temporal_mode.value,
            min_similarity=payload.min_similarity,
            date_from=payload.date_from,
            date_to=payload.date_to,
            include_archived=payload.include_archived,
        )
        items = result["items"]
        return {
            "query": payload.query,
            "results": items,
            "total": len(items),
            "temporal_mode": metadata["temporal_mode"],
            "interpretation": metadata["interpretation"],
            "embedding_model": metadata["embedding_model"],
            "embedding_dimension": metadata["embedding_dimension"],
            "threshold": metadata["threshold"],
        }

    # ------------------------------------------------------------------- answer
    def answer(
        self,
        payload: RetrievalAnswerRequest,
        *,
        conversation_context: str | None = None,
    ) -> dict[str, Any]:
        metadata, result = self._retrieve(
            text=payload.question,
            top_k=payload.top_k,
            category=payload.category.value if payload.category else None,
            status=payload.status.value if payload.status else None,
            temporal_mode=payload.temporal_mode.value,
            min_similarity=payload.min_similarity,
            date_from=payload.date_from,
            date_to=payload.date_to,
            include_archived=payload.include_archived,
        )
        items = result["items"]
        if not items:
            return {
                "question": payload.question,
                "answer": NO_EVIDENCE_MESSAGE,
                "answer_source": "no_evidence",
                "evidence": [],
                "confidence_note": (
                    "No stored memory passed the configured similarity threshold; "
                    "no answer was generated."
                ),
                "memory_ids": [],
                "embedding_model": metadata["embedding_model"],
                "temporal_mode": metadata["temporal_mode"],
            }

        generated = self.answers.answer(
            payload.question,
            metadata["context"],
            use_llm=payload.use_llm,
            conversation_context=conversation_context,
        )
        evidence = [
            item
            for item in items
            if item.get("memory_id") in set(metadata["context"]["memory_ids"])
        ]
        return {
            "question": payload.question,
            "answer": generated["answer"],
            "answer_source": generated["answer_source"],
            "evidence": evidence,
            "confidence_note": generated["confidence_note"],
            "memory_ids": [item["memory_id"] for item in evidence],
            "embedding_model": metadata["embedding_model"],
            "temporal_mode": metadata["temporal_mode"],
        }
