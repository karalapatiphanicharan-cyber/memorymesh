"""Candidate storage and the review lifecycle.

Extraction never writes a memory. A reviewer approves a candidate, which
creates a memory through the Phase 3 service, preserves provenance in
``memory_sources`` and records the approval in the audit trail. Rejection keeps
the candidate for audit and never creates a memory.
"""

from __future__ import annotations

from typing import Any

from pymongo import DESCENDING, ReturnDocument
from pymongo.database import Database as MongoDatabase

from app.database.collections import MEMORY_CANDIDATES, MEMORY_SOURCES
from app.extraction.validator import CandidateValidationError, validate_candidate
from app.models.candidate import CandidateStatus, ExtractionMethod
from app.models.memory import MemoryStatus
from app.schemas.candidate import (
    CandidateApproveRequest,
    CandidateRejectRequest,
    TemporalInfo,
)
from app.schemas.memory import MemoryCreate
from app.services.event_service import EventService
from app.services.memory_service import MemoryService
from app.utils.exceptions import InvalidStateError, NotFoundError, ValidationAppError
from app.utils.object_id import new_id, utcnow
from app.utils.pagination import Pagination
from app.utils.serializers import strip_object_id


class CandidateService:
    def __init__(
        self,
        database: MongoDatabase,
        memories: MemoryService,
        events: EventService,
    ) -> None:
        self.database = database
        self.collection = database[MEMORY_CANDIDATES]
        self.sources = database[MEMORY_SOURCES]
        self.memories = memories
        self.events = events

    # ------------------------------------------------------------------ storage
    @staticmethod
    def _document(candidate: dict) -> dict:
        temporal = candidate.get("temporal") or {}
        return {
            "candidate_id": candidate["candidate_id"],
            "subject": candidate["subject"],
            "attribute": candidate["attribute"],
            "value": candidate["value"],
            "category": str(candidate["category"]),
            "context": candidate.get("context", ""),
            "source_text": candidate["source_text"],
            "source_type": candidate.get("source_type", "user_input"),
            "confidence": float(candidate["confidence"]),
            "extraction_method": str(candidate.get("extraction_method", "rules")),
            "temporal": {
                "valid_from": temporal.get("valid_from"),
                "valid_to": temporal.get("valid_to"),
                "temporal_expression": temporal.get("temporal_expression"),
            },
            "status": candidate.get("status", CandidateStatus.PENDING_REVIEW.value),
            "created_at": candidate.get("created_at") or utcnow(),
            "reviewed_at": candidate.get("reviewed_at"),
            "memory_id": candidate.get("memory_id"),
            "rejection_reason": candidate.get("rejection_reason"),
        }

    def persist_many(self, candidates: list[dict]) -> list[dict]:
        if not candidates:
            return []
        documents = [self._document(candidate) for candidate in candidates]
        self.collection.insert_many(documents)
        return [strip_object_id(document) for document in documents]

    # ------------------------------------------------------------------ queries
    def list(
        self,
        pagination: Pagination,
        *,
        status: str | None = None,
        category: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        query: dict[str, Any] = {}
        if status:
            query["status"] = status
        if category:
            query["category"] = category
        total = self.collection.count_documents(query)
        cursor = (
            self.collection.find(query)
            .sort("created_at", DESCENDING)
            .skip(pagination.skip)
            .limit(pagination.limit)
        )
        return [strip_object_id(document) for document in cursor], total

    def get(self, candidate_id: str) -> dict[str, Any]:
        document = self.collection.find_one({"candidate_id": candidate_id})
        if document is None:
            raise NotFoundError(
                f"Candidate '{candidate_id}' was not found",
                code="CANDIDATE_NOT_FOUND",
            )
        return strip_object_id(document)

    # ------------------------------------------------------------------ review
    def _already_reviewed(self, candidate: dict) -> InvalidStateError:
        state = candidate.get("status")
        if state == CandidateStatus.APPROVED.value:
            message = (
                f"Candidate '{candidate['candidate_id']}' was already approved"
                + (
                    f" and created memory '{candidate['memory_id']}'."
                    if candidate.get("memory_id")
                    else "."
                )
            )
        elif state == CandidateStatus.REJECTED.value:
            message = f"Candidate '{candidate['candidate_id']}' was already rejected."
        else:  # pragma: no cover - claim race fallback
            message = f"Candidate '{candidate['candidate_id']}' is not pending review."
        return InvalidStateError(
            message,
            code="CANDIDATE_ALREADY_REVIEWED",
            details={
                "status": state,
                "memory_id": candidate.get("memory_id"),
            },
        )

    def approve(
        self,
        candidate_id: str,
        payload: CandidateApproveRequest | None = None,
        reviewer: str = "reviewer",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        existing = self.get(candidate_id)
        if existing["status"] != CandidateStatus.PENDING_REVIEW.value:
            raise self._already_reviewed(existing)

        changes = payload.model_dump(exclude_unset=True) if payload else {}
        temporal_override = changes.pop("temporal", None)
        merged = {**existing, **changes}
        if temporal_override is not None:
            temporal = (
                temporal_override.model_dump()
                if isinstance(temporal_override, TemporalInfo)
                else temporal_override
            )
        else:
            temporal = existing.get("temporal") or {}

        try:
            validated = validate_candidate(
                subject=merged["subject"],
                attribute=merged["attribute"],
                value=merged["value"],
                category=merged.get("category"),
                confidence=merged["confidence"],
                temporal=temporal,
                source_text=existing["source_text"],
                source_type=existing.get("source_type", "user_input"),
                context=merged.get("context", ""),
            )
        except CandidateValidationError as exc:
            raise ValidationAppError(
                "The candidate could not be approved because it is invalid.",
                details={"errors": exc.errors},
            ) from exc

        now = utcnow()
        claimed = self.collection.find_one_and_update(
            {
                "candidate_id": candidate_id,
                "status": CandidateStatus.PENDING_REVIEW.value,
            },
            {
                "$set": {
                    "status": CandidateStatus.APPROVED.value,
                    "reviewed_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        if claimed is None:
            raise self._already_reviewed(self.get(candidate_id))

        # A memory source record keeps the candidate, the original sentence and
        # the extracted value together, so provenance survives later edits.
        source_id = new_id("src")
        self.sources.insert_one(
            {
                "source_id": source_id,
                "source_type": "extraction_candidate",
                "source_reference": candidate_id,
                "candidate_id": candidate_id,
                "source_text": existing["source_text"],
                "description": (
                    f"Candidate {candidate_id} extracted from "
                    f"{existing.get('source_type', 'user_input')}"
                ),
                "created_at": now,
            }
        )

        try:
            memory = self.memories.create(
                self._memory_payload(validated, source_id),
                event_explanation=(
                    f"Candidate {candidate_id} approved by {reviewer} and promoted "
                    f"to a memory. Source: “{existing['source_text']}”."
                ),
            )
        except Exception:
            # Leave the review queue exactly as it was so the reviewer can retry.
            self.sources.delete_one({"source_id": source_id})
            self.collection.update_one(
                {"candidate_id": candidate_id, "status": CandidateStatus.APPROVED.value},
                {"$set": {"status": CandidateStatus.PENDING_REVIEW.value, "reviewed_at": None}},
            )
            raise

        self.sources.update_one(
            {"source_id": source_id}, {"$set": {"memory_id": memory["memory_id"]}}
        )
        self.collection.update_one(
            {"candidate_id": candidate_id},
            {
                "$set": {
                    "subject": validated["subject"],
                    "attribute": validated["attribute"],
                    "value": validated["value"],
                    "category": validated["category"],
                    "context": validated["context"],
                    "confidence": validated["confidence"],
                    "temporal": validated["temporal"],
                    "memory_id": memory["memory_id"],
                }
            },
        )
        candidate = self.get(candidate_id)
        return candidate, memory

    def _memory_payload(self, candidate: dict, source_id: str) -> MemoryCreate:
        temporal = candidate.get("temporal") or {}
        valid_from = temporal.get("valid_from")
        valid_to = temporal.get("valid_to")

        # Phase 4 approval creates a normal memory. A complete interval ending
        # in the past is recorded as historical; an incomplete interval stays on
        # the candidate for Phase 5 rather than inventing a missing boundary.
        if not valid_from:
            valid_to = None
        status = (
            MemoryStatus.HISTORICAL
            if valid_to and valid_to < utcnow()
            else MemoryStatus.CURRENT
        )

        source_note = (
            f"Source ({candidate.get('source_type', 'user_input').replace('_', ' ')}): "
            f"“{candidate['source_text']}”"
        )
        context = (
            f"{candidate['context']} — {source_note}"
            if candidate.get("context")
            else source_note
        )

        return MemoryCreate(
            subject=candidate["subject"],
            attribute=candidate["attribute"],
            value=candidate["value"],
            category=candidate["category"],
            context=context[:2000],
            confidence=candidate["confidence"],
            source="Conversation",
            source_id=source_id,
            valid_from=valid_from,
            valid_to=valid_to,
            status=status,
        )

    def reject(
        self,
        candidate_id: str,
        payload: CandidateRejectRequest | None = None,
    ) -> dict[str, Any]:
        existing = self.get(candidate_id)
        if existing["status"] != CandidateStatus.PENDING_REVIEW.value:
            raise self._already_reviewed(existing)

        now = utcnow()
        updated = self.collection.find_one_and_update(
            {
                "candidate_id": candidate_id,
                "status": CandidateStatus.PENDING_REVIEW.value,
            },
            {
                "$set": {
                    "status": CandidateStatus.REJECTED.value,
                    "reviewed_at": now,
                    "rejection_reason": (payload.reason if payload else None),
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        if updated is None:
            raise self._already_reviewed(self.get(candidate_id))
        return strip_object_id(updated)
