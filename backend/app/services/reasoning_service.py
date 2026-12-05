"""Application service for Phase 5 candidate reasoning.

Analysis is read-only with respect to memories. Resolution is a separate call
that claims the candidate, runs the resolution engine and returns the candidate,
the affected memories and the recorded conflict.
"""

from __future__ import annotations

from datetime import UTC
from typing import Any

from pymongo import DESCENDING, ReturnDocument
from pymongo.database import Database as MongoDatabase

from app.config import Settings, get_settings
from app.database.collections import MEMORIES, MEMORY_CANDIDATES
from app.extraction.date_extractor import extract_temporal
from app.extraction.validator import CandidateValidationError, validate_candidate
from app.models.reasoning import DecisionType, ResolutionStatus, ReviewStatus
from app.reasoning.ambiguity_handler import review_questions
from app.reasoning.conflict_detector import ConflictDetector
from app.reasoning.decision_engine import DecisionConfig, DecisionEngine
from app.reasoning.memory_matcher import MemoryMatcher
from app.reasoning.resolution_engine import ResolutionEngine
from app.reasoning.temporal_reasoner import TemporalReasoner
from app.schemas.candidate import CandidateApproveRequest, CandidateResponse
from app.schemas.memory import MemoryResponse
from app.schemas.reasoning import (
    MatchedMemoryResponse,
    ReasoningAnalysisResponse,
    TemporalAnalysisResponse,
)
from app.schemas.resolution import ReasoningResolutionResponse
from app.services.embedding_sync_service import EmbeddingSyncService
from app.utils.exceptions import InvalidStateError, NotFoundError, ValidationAppError
from app.utils.object_id import utcnow
from app.utils.pagination import Pagination


class ReasoningService:
    def __init__(
        self,
        database: MongoDatabase,
        settings: Settings | None = None,
        embedding_sync: EmbeddingSyncService | None = None,
    ) -> None:
        self.database = database
        self.candidates = database[MEMORY_CANDIDATES]
        self.memories = database[MEMORIES]
        self.embedding_sync = embedding_sync
        config = settings or get_settings()
        self.matcher = MemoryMatcher(config.reasoning_max_matches)
        self.detector = ConflictDetector()
        self.temporal = TemporalReasoner()
        self.decider = DecisionEngine(
            DecisionConfig(
                auto_resolve_threshold=config.reasoning_auto_resolve_threshold,
                review_threshold=config.reasoning_review_threshold,
            )
        )
        self.resolver = ResolutionEngine(database)

    # ------------------------------------------------------------------ helpers
    def _candidate(self, candidate_id: str) -> dict[str, Any]:
        document = self.candidates.find_one({"candidate_id": candidate_id})
        if document is None:
            raise NotFoundError(
                f"Candidate '{candidate_id}' was not found",
                code="CANDIDATE_NOT_FOUND",
            )
        return {key: value for key, value in document.items() if key != "_id"}

    def _pending(self, candidate: dict[str, Any]) -> None:
        if candidate.get("status") != "pending_review":
            raise InvalidStateError(
                "Only a candidate waiting for review can be reasoned about.",
                code="REASONING_STATE_INVALID",
                details={"status": candidate.get("status")},
            )
        if candidate.get("resolution_status") in {
            ResolutionStatus.RESOLVED.value,
            ResolutionStatus.REJECTED.value,
        }:
            raise InvalidStateError(
                "This candidate was already resolved.",
                code="REASONING_ALREADY_RESOLVED",
            )

    @staticmethod
    def incoming(candidate: dict[str, Any]) -> dict[str, Any]:
        return {
            "subject": candidate["subject"],
            "attribute": candidate["attribute"],
            "value": candidate["value"],
            "category": candidate["category"],
            "context": candidate.get("context", ""),
            "confidence": float(candidate["confidence"]),
            "source_text": candidate.get("source_text", ""),
            "source_type": candidate.get("source_type", "user_input"),
            "temporal": candidate.get("temporal") or {},
        }

    def _existing(self, candidate: dict[str, Any]) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"status": {"$ne": "archived"}}
        exclude = {candidate["memory_id"]} if candidate.get("memory_id") else set()
        return [
            document
            for document in self.memories.find(query).sort("updated_at", DESCENDING)
            if document.get("memory_id") not in exclude
        ]

    def _apply_edits(
        self, candidate: dict[str, Any], payload: CandidateApproveRequest | None
    ) -> dict[str, Any]:
        if payload is None or not payload.model_fields_set:
            return candidate
        changes = payload.model_dump(exclude_unset=True)
        temporal_override = changes.pop("temporal", None)
        merged = {**candidate, **changes}
        temporal = (
            temporal_override.model_dump()
            if hasattr(temporal_override, "model_dump")
            else temporal_override
            if temporal_override is not None
            else candidate.get("temporal") or {}
        )
        try:
            validated = validate_candidate(
                subject=merged["subject"],
                attribute=merged["attribute"],
                value=merged["value"],
                category=merged.get("category"),
                confidence=merged["confidence"],
                temporal=temporal,
                source_text=candidate["source_text"],
                source_type=candidate.get("source_type", "user_input"),
                context=merged.get("context", ""),
            )
        except CandidateValidationError as exc:
            raise ValidationAppError(
                "The candidate could not be analysed because it is invalid.",
                details={"errors": exc.errors},
            ) from exc
        self.candidates.update_one(
            {"candidate_id": candidate["candidate_id"]},
            {
                "$set": {
                    "subject": validated["subject"],
                    "attribute": validated["attribute"],
                    "value": validated["value"],
                    "category": validated["category"],
                    "context": validated["context"],
                    "confidence": validated["confidence"],
                    "temporal": validated["temporal"],
                }
            },
        )
        return self._candidate(candidate["candidate_id"])

    # ------------------------------------------------------------------ analyze
    def analyze(
        self,
        candidate_id: str,
        payload: CandidateApproveRequest | None = None,
    ) -> dict[str, Any]:
        candidate = self._candidate(candidate_id)
        self._pending(candidate)
        candidate = self._apply_edits(candidate, payload)
        try:
            validate_candidate(
                subject=candidate["subject"],
                attribute=candidate["attribute"],
                value=candidate["value"],
                category=candidate.get("category"),
                confidence=candidate["confidence"],
                temporal=candidate.get("temporal") or {},
                source_text=candidate["source_text"],
                source_type=candidate.get("source_type", "user_input"),
                context=candidate.get("context", ""),
            )
        except CandidateValidationError as exc:
            raise ValidationAppError(
                "The candidate cannot be analysed because it is invalid.",
                details={"errors": exc.errors},
            ) from exc
        incoming = self.incoming(candidate)
        matches = self.matcher.match(incoming, self._existing(candidate))
        primary = matches[0].memory if matches else None
        temporal = self.temporal.assess(incoming, primary)
        detections = {
            match.memory["memory_id"]: self.detector.detect(incoming, match, temporal)
            for match in matches
        }
        decision = self.decider.decide(incoming, matches, detections, temporal)
        questions = review_questions(incoming, matches, decision, temporal)
        requires_review = decision.requires_review or bool(questions)
        now = utcnow()
        matched_memories = [match.as_dict() for match in matches]
        fields = {
            "decision_type": decision.decision.value,
            "decision_explanation": decision.explanation,
            "decision_confidence": decision.confidence,
            "requires_review": requires_review,
            "review_status": (
                ReviewStatus.NEEDS_REVIEW.value
                if requires_review
                else ReviewStatus.AUTO_READY.value
            ),
            "resolution_status": ResolutionStatus.UNRESOLVED.value,
            "analysis_at": now,
            "matched_memory_ids": [match.memory["memory_id"] for match in matches],
            "affected_memory_ids": decision.affected_memory_ids,
            "matched_memories": matched_memories,
            "reasoning_factors": decision.factors,
            "temporal_analysis": temporal.as_dict(),
            "review_questions": questions,
            "clarification": candidate.get("clarification"),
        }
        self.candidates.update_one(
            {"candidate_id": candidate_id}, {"$set": fields}
        )
        return self._response(self._candidate(candidate_id))

    def get(self, candidate_id: str) -> dict[str, Any]:
        candidate = self._candidate(candidate_id)
        if not candidate.get("decision_type"):
            raise NotFoundError(
                f"Candidate '{candidate_id}' has not been analysed yet",
                code="REASONING_NOT_FOUND",
            )
        return self._response(candidate)

    def review(self, pagination: Pagination) -> tuple[list[dict[str, Any]], int]:
        query = {
            "status": "pending_review",
            "review_status": ReviewStatus.NEEDS_REVIEW.value,
            "resolution_status": ResolutionStatus.UNRESOLVED.value,
        }
        total = self.candidates.count_documents(query)
        cursor = (
            self.candidates.find(query)
            .sort("analysis_at", DESCENDING)
            .skip(pagination.skip)
            .limit(pagination.limit)
        )
        return [
            self._response({key: value for key, value in doc.items() if key != "_id"})
            for doc in cursor
        ], total

    # ------------------------------------------------------------------ resolve
    def resolve(
        self,
        candidate_id: str,
        *,
        decision: DecisionType | None = None,
        note: str | None = None,
        confirmed: bool = False,
    ) -> dict[str, Any]:
        analysis = self.get(candidate_id)
        candidate = self._candidate(candidate_id)
        self._pending(candidate)
        if analysis["resolution_status"] in {
            ResolutionStatus.RESOLVED.value,
            ResolutionStatus.REJECTED.value,
        }:
            raise InvalidStateError(
                "This candidate was already resolved.",
                code="REASONING_ALREADY_RESOLVED",
            )

        if analysis["requires_review"] and decision is None and not confirmed:
            raise InvalidStateError(
                "This decision needs human confirmation. Confirm it or choose a decision.",
                code="REVIEW_REQUIRED",
                details={
                    "questions": analysis.get("review_questions", []),
                    "proposed_decision": analysis["decision"],
                },
            )

        chosen = decision or DecisionType(analysis["decision"])
        claimed = self.candidates.find_one_and_update(
            {
                "candidate_id": candidate_id,
                "status": "pending_review",
                "resolution_status": {
                    "$nin": [
                        ResolutionStatus.RESOLVED.value,
                        ResolutionStatus.REJECTED.value,
                        ResolutionStatus.APPLYING.value,
                    ]
                },
            },
            {"$set": {"resolution_status": ResolutionStatus.APPLYING.value}},
            return_document=ReturnDocument.AFTER,
        )
        if claimed is None:
            latest = self._candidate(candidate_id)
            if latest.get("resolution_status") == ResolutionStatus.APPLYING.value:
                raise InvalidStateError(
                    "This candidate is already being resolved.",
                    code="REASONING_IN_PROGRESS",
                )
            raise InvalidStateError(
                "This candidate is no longer pending review.",
                code="REASONING_STATE_INVALID",
            )

        claimed_candidate = {
            key: value for key, value in claimed.items() if key != "_id"
        }
        try:
            result = self.resolver.execute(
                claimed_candidate,
                {
                    **analysis,
                    "matched_memory_ids": analysis.get("matched_memory_ids", []),
                    "temporal": analysis.get("temporal", {}),
                },
                chosen,
                note,
            )
        except Exception:
            self.candidates.update_one(
                {"candidate_id": candidate_id, "status": "pending_review"},
                {
                    "$set": {
                        "resolution_status": ResolutionStatus.UNRESOLVED.value,
                        "review_status": analysis["review_status"],
                    }
                },
            )
            raise

        self.candidates.update_one(
            {"candidate_id": candidate_id},
            {
                "$set": {
                    "affected_memory_ids": result.get("affected_memory_ids", []),
                    "memory_id": (
                        result.get("memory") or {}
                    ).get("memory_id"),
                }
            },
        )
        updated = self._response(self._candidate(candidate_id))
        memory = result.get("memory")
        if self.embedding_sync is not None:
            for affected in result.get("affected_memory_ids", []):
                document = self.memories.find_one({"memory_id": affected})
                if document is not None:
                    self.embedding_sync.sync_memory(document)
        return {
            "analysis": updated,
            "candidate": updated["candidate"],
            "memory": MemoryResponse(**memory) if memory else None,
            "affected_memory_ids": result.get("affected_memory_ids", []),
            "conflict_ids": result.get("conflict_ids", []),
            "message": result.get("message", "Decision applied."),
        }

    def confirm(
        self,
        candidate_id: str,
        *,
        decision: DecisionType | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        return self.resolve(
            candidate_id, decision=decision, note=note, confirmed=True
        )

    def clarify(self, candidate_id: str, clarification: str) -> dict[str, Any]:
        candidate = self._candidate(candidate_id)
        self._pending(candidate)
        now = utcnow()
        base_context = candidate.get("context") or ""
        context = (
            f"{base_context} — Clarification: {clarification}".strip()[:2000]
        )
        temporal = extract_temporal(clarification, reference=now)
        changes: dict[str, Any] = {
            "context": context,
            "clarification": clarification,
            "resolution_status": ResolutionStatus.UNRESOLVED.value,
            "decision_type": None,
            "decision_explanation": None,
            "decision_confidence": None,
            "requires_review": False,
            "review_status": ReviewStatus.NOT_ANALYZED.value,
            "analysis_at": None,
            "matched_memory_ids": [],
            "affected_memory_ids": [],
            "matched_memories": [],
            "reasoning_factors": {},
            "temporal_analysis": None,
            "review_questions": [],
        }
        if (
            temporal.valid_from
            or temporal.valid_to
            or temporal.temporal_expression
        ):
            current_temporal = dict(candidate.get("temporal") or {})
            current_temporal.update(
                {
                    key: value
                    for key, value in temporal.as_dict().items()
                    if value is not None
                }
            )
            changes["temporal"] = current_temporal
        self.candidates.update_one(
            {"candidate_id": candidate_id}, {"$set": changes}
        )
        return self.analyze(candidate_id)

    # ---------------------------------------------------------------- responses
    def _response(self, candidate: dict[str, Any]) -> dict[str, Any]:
        base = {
            "candidate_id": candidate["candidate_id"],
            "candidate": CandidateResponse(**candidate),
            "decision": candidate["decision_type"],
            "confidence": candidate.get("decision_confidence") or 0.0,
            "requires_review": bool(candidate.get("requires_review", False)),
            "review_status": candidate.get("review_status")
            or ReviewStatus.NOT_ANALYZED.value,
            "resolution_status": candidate.get("resolution_status")
            or ResolutionStatus.UNRESOLVED.value,
            "explanation": candidate.get("decision_explanation") or "",
            "conflict_type": (candidate.get("reasoning_factors") or {}).get(
                "conflict_type"
            )
            or self._conflict_type(candidate),
            "matched_memories": [
                MatchedMemoryResponse(**item)
                for item in candidate.get("matched_memories") or []
            ],
            "matched_memory_ids": candidate.get("matched_memory_ids") or [],
            "affected_memory_ids": candidate.get("affected_memory_ids") or [],
            "temporal": candidate.get("temporal_analysis")
            or {
                "relation": "unknown",
                "sufficient": False,
                "expression": None,
                "new_valid_from": None,
                "new_valid_to": None,
                "old_valid_to": None,
                "reasons": [],
            },
            "factors": candidate.get("reasoning_factors") or {},
            "review_questions": candidate.get("review_questions") or [],
            "analyzed_at": candidate.get("analysis_at"),
            "resolved_at": candidate.get("resolved_at"),
            "memory_id": candidate.get("memory_id"),
            "clarification": candidate.get("clarification"),
        }
        return base

    @staticmethod
    def _conflict_type(candidate: dict[str, Any]) -> str:
        return "contradiction"

    def _analysis_payload(self, candidate: dict[str, Any]) -> dict[str, Any]:
        """Kept for callers that need the stored analysis without the response wrapper."""
        return self._response(candidate)
