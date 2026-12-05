"""Chat memory proposals: extract → analyse → propose → approve/reject.

Phase 7 does not implement a second memory write path. A proposal wraps a real
Phase 4 candidate and its Phase 5 analysis:

* approval of a new fact runs the Phase 5 COEXIST resolution, which creates the
  memory, links related memories, writes history/audit rows and refreshes
  affected embeddings through ``ReasoningService``;
* approval of a correction applies the analysed REPLACE/MODIFY/COEXIST decision;
* deletion archives the target memory (never a hard delete).

Nothing is written by extraction or analysis alone.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pymongo.database import Database as MongoDatabase

from app.conversations.conversation_repository import ConversationRepository
from app.models.conversation import ProposalKind, ProposalStatus
from app.models.memory import MemoryCategory
from app.models.reasoning import DecisionType
from app.schemas.candidate import CandidateApproveRequest, CandidateRejectRequest, TemporalInfo
from app.schemas.chat import ProposalApproveRequest, ProposalRejectRequest, ProposalUpdateRequest
from app.services.candidate_service import CandidateService
from app.services.memory_service import MemoryService
from app.services.reasoning_service import ReasoningService
from app.utils.exceptions import InvalidStateError, NotFoundError, ValidationAppError
from app.utils.object_id import new_id, utcnow
from app.utils.serializers import strip_object_id

DUPLICATE_MESSAGE = (
    "This information already appears to be stored with the same value, so no "
    "new memory will be created."
)
DELETION_CONFIRMATION = (
    "Deleting a permanent memory requires explicit confirmation. Nothing has been "
    "deleted yet."
)


def _as_dict(item: Any) -> dict[str, Any]:
    """Reasoning responses mix dicts and Pydantic models; store plain data."""
    if item is None:
        return {}
    if isinstance(item, dict):
        return item
    if hasattr(item, "model_dump"):
        return item.model_dump()
    return dict(item)


def _summary(memory: Any) -> dict[str, Any]:
    data = _as_dict(memory)
    return {
        "memory_id": data.get("memory_id"),
        "subject": data.get("subject"),
        "attribute": data.get("attribute"),
        "value": data.get("value"),
        "category": data.get("category"),
        "status": data.get("status"),
        "valid_from": data.get("valid_from"),
        "valid_to": data.get("valid_to"),
    }


def _temporal(value: dict[str, Any] | None) -> dict[str, Any]:
    value = value or {}
    return {
        "valid_from": value.get("valid_from"),
        "valid_to": value.get("valid_to"),
        "temporal_expression": value.get("temporal_expression"),
    }


class MemoryProposalService:
    def __init__(
        self,
        database: MongoDatabase,
        candidates: CandidateService,
        reasoning: ReasoningService,
        memories: MemoryService,
    ) -> None:
        self.database = database
        self.repository = ConversationRepository(database)
        self.candidates = candidates
        self.reasoning = reasoning
        self.memories = memories

    # ------------------------------------------------------------------- helpers
    def _not_found(self, proposal_id: str) -> NotFoundError:
        return NotFoundError(
            f"Proposal '{proposal_id}' was not found", code="PROPOSAL_NOT_FOUND"
        )

    def get(self, proposal_id: str) -> dict[str, Any]:
        document = self.repository.get_proposal(proposal_id)
        if document is None:
            raise self._not_found(proposal_id)
        return document

    def serialize(self, document: dict[str, Any]) -> dict[str, Any]:
        payload = dict(document)
        payload.setdefault("existing", [])
        payload.setdefault("related", [])
        payload.setdefault("analysis", {})
        payload.setdefault("requires_review", False)
        payload.setdefault("requires_confirmation", False)
        payload.setdefault("created_at", utcnow())
        payload.setdefault("updated_at", payload["created_at"])
        return payload

    def list_for_conversation(self, conversation_id: str) -> list[dict[str, Any]]:
        return [
            self.serialize(document)
            for document in self.repository.list_proposals(conversation_id)
        ]

    @staticmethod
    def _analysis_snapshot(analysis: dict[str, Any]) -> dict[str, Any]:
        return {
            "decision": analysis.get("decision"),
            "confidence": analysis.get("confidence"),
            "requires_review": analysis.get("requires_review"),
            "explanation": analysis.get("explanation"),
            "conflict_type": analysis.get("conflict_type"),
            "matched_memories": [
                _as_dict(item) for item in analysis.get("matched_memories") or []
            ],
            "matched_memory_ids": analysis.get("matched_memory_ids") or [],
            "affected_memory_ids": analysis.get("affected_memory_ids") or [],
            "temporal": analysis.get("temporal") or {},
            "review_questions": analysis.get("review_questions") or [],
            "factors": analysis.get("factors") or {},
        }

    def _base_document(
        self,
        *,
        conversation_id: str,
        message_id: str,
        kind: ProposalKind,
        requires_confirmation: bool,
    ) -> dict[str, Any]:
        now = utcnow()
        return {
            "proposal_id": new_id("prop"),
            "conversation_id": conversation_id,
            "message_id": message_id,
            "kind": kind.value,
            "status": ProposalStatus.PENDING.value,
            "candidate_id": None,
            "target_memory_id": None,
            "target_memory": None,
            "memory_id": None,
            "proposed": None,
            "existing": [],
            "related": [],
            "analysis": {},
            "conflict_type": None,
            "decision": None,
            "explanation": None,
            "requires_review": False,
            "requires_confirmation": requires_confirmation,
            "message": None,
            "created_at": now,
            "updated_at": now,
            "resolved_at": None,
        }

    # ------------------------------------------------------------- create add/update
    def create_from_candidates(
        self,
        *,
        conversation_id: str,
        message_id: str,
        candidates: list[dict[str, Any]],
        kind: ProposalKind,
        related: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        if not candidates:
            return []
        stored = self.candidates.persist_many(candidates)
        proposals: list[dict[str, Any]] = []
        related_summaries = [
            _summary(item) for item in (related or []) if item.get("memory_id")
        ]
        for candidate in stored:
            # Read-only Phase 5 analysis. It persists analysis fields on the
            # candidate but never creates or changes a memory.
            analysis = self.reasoning.analyze(candidate["candidate_id"])
            decision = analysis.get("decision")
            duplicate = decision == DecisionType.REJECT.value
            document = self._base_document(
                conversation_id=conversation_id,
                message_id=message_id,
                kind=kind,
                requires_confirmation=(
                    kind is ProposalKind.UPDATE
                    or bool(analysis.get("requires_review"))
                ),
            )
            document.update(
                {
                    "candidate_id": candidate["candidate_id"],
                    "proposed": {
                        "subject": candidate["subject"],
                        "attribute": candidate["attribute"],
                        "value": candidate["value"],
                        "category": candidate["category"],
                        "context": candidate.get("context", ""),
                        "confidence": candidate.get("confidence", 0.8),
                        "temporal": _temporal(candidate.get("temporal")),
                    },
                    "existing": [
                        _summary(item)
                        for item in analysis.get("matched_memories") or []
                    ],
                    "related": related_summaries,
                    "analysis": self._analysis_snapshot(analysis),
                    "conflict_type": analysis.get("conflict_type"),
                    "decision": decision,
                    "explanation": analysis.get("explanation"),
                    "requires_review": bool(analysis.get("requires_review")),
                    "status": (
                        ProposalStatus.DUPLICATE.value
                        if duplicate
                        else ProposalStatus.PENDING.value
                    ),
                    "message": DUPLICATE_MESSAGE if duplicate else None,
                }
            )
            self.repository.add_proposal(document)
            proposals.append(self.serialize(strip_object_id(document)))

        # A correction sentence often restates the old value ("I no longer live
        # in X. I live in Y now."). The duplicate record of X is noise when a
        # real replacement was produced, so hide it and keep the change.
        if kind is ProposalKind.UPDATE:
            changed = [
                item
                for item in proposals
                if item.get("status") != ProposalStatus.DUPLICATE.value
            ]
            if changed:
                proposals = changed
        return proposals

    def create_delete_proposal(
        self,
        *,
        conversation_id: str,
        message_id: str,
        target: dict[str, Any],
        request_text: str,
    ) -> dict[str, Any]:
        document = self._base_document(
            conversation_id=conversation_id,
            message_id=message_id,
            kind=ProposalKind.DELETE,
            requires_confirmation=True,
        )
        document.update(
            {
                "target_memory_id": target.get("memory_id"),
                "target_memory": _summary(target),
                "existing": [_summary(target)],
                "explanation": (
                    f"The request “{request_text[:200]}” identifies this stored "
                    "memory. Deleting archives the record; history is retained."
                ),
                "message": DELETION_CONFIRMATION,
            }
        )
        self.repository.add_proposal(document)
        return self.serialize(strip_object_id(document))

    # ------------------------------------------------------------------- approval
    def approve(
        self, proposal_id: str, payload: ProposalApproveRequest | None = None
    ) -> dict[str, Any]:
        proposal = self.get(proposal_id)
        status = proposal.get("status")
        if status == ProposalStatus.DUPLICATE.value:
            raise InvalidStateError(
                DUPLICATE_MESSAGE,
                code="PROPOSAL_DUPLICATE",
                details={"proposal_id": proposal_id},
            )
        if status != ProposalStatus.PENDING.value:
            raise InvalidStateError(
                "This proposal was already resolved.",
                code="PROPOSAL_ALREADY_RESOLVED",
                details={"status": status},
            )

        if proposal.get("kind") == ProposalKind.DELETE.value:
            return self._approve_delete(proposal, payload)

        return self._approve_memory(proposal, payload)

    def _approve_delete(
        self,
        proposal: dict[str, Any],
        payload: ProposalApproveRequest | None,
    ) -> dict[str, Any]:
        target_id = proposal.get("target_memory_id")
        if not target_id:
            raise ValidationAppError("This proposal has no deletion target.")
        memory = self.memories.get(target_id)
        if memory.get("status") == "archived":
            archived = memory
        else:
            archived = self.memories.archive(target_id)
        message = (
            f"“{memory.get('attribute')}: {memory.get('value')}” was archived. "
            "History and audit records were retained, and it is excluded from "
            "semantic retrieval."
        )
        updated = self.repository.update_proposal(
            proposal["proposal_id"],
            {
                "status": ProposalStatus.APPROVED.value,
                "memory_id": target_id,
                "resolved_at": utcnow(),
                "message": message,
                "explanation": (payload.note if payload else None)
                or proposal.get("explanation"),
            },
        )
        return {
            "proposal": self.serialize(updated or proposal),
            "message": message,
            "memory_id": target_id,
            "affected_memory_ids": [target_id],
            "conflict_ids": [],
        }

    def _approve_memory(
        self,
        proposal: dict[str, Any],
        payload: ProposalApproveRequest | None,
    ) -> dict[str, Any]:
        candidate_id = proposal.get("candidate_id")
        if not candidate_id:
            raise ValidationAppError("This proposal has no candidate to approve.")
        candidate = self.candidates.get(candidate_id)
        if candidate.get("status") != "pending_review":
            raise InvalidStateError(
                "The underlying candidate was already reviewed.",
                code="PROPOSAL_CANDIDATE_STATE",
                details={"status": candidate.get("status")},
            )

        requested = payload.decision if payload else None
        analysed = proposal.get("decision")
        if requested is None and not analysed:
            raise ValidationAppError(
                "This proposal has no analysed decision to apply."
            )
        decision = requested or DecisionType(analysed)
        note = (payload.note if payload else None) or "Approved through chat."
        result = self.reasoning.resolve(
            candidate_id, decision=decision, note=note, confirmed=True
        )

        memory = _as_dict(result.get("memory"))
        memory_id = memory.get("memory_id")
        if decision is DecisionType.REJECT:
            status = ProposalStatus.REJECTED.value
            message = result.get("message", "The candidate was rejected.")
        else:
            status = ProposalStatus.APPROVED.value
            message = result.get("message", "The memory proposal was applied.")

        updated = self.repository.update_proposal(
            proposal["proposal_id"],
            {
                "status": status,
                "decision": decision.value,
                "memory_id": memory_id,
                "resolved_at": utcnow(),
                "message": message,
                "requires_confirmation": False,
            },
        )
        return {
            "proposal": self.serialize(updated or proposal),
            "message": message,
            "memory_id": memory_id,
            "affected_memory_ids": result.get("affected_memory_ids", []),
            "conflict_ids": result.get("conflict_ids", []),
        }

    # ------------------------------------------------------------------- editing
    def update(
        self, proposal_id: str, payload: ProposalUpdateRequest
    ) -> dict[str, Any]:
        proposal = self.get(proposal_id)
        if proposal.get("status") != ProposalStatus.PENDING.value:
            raise InvalidStateError(
                "Only a pending proposal can be edited.",
                code="PROPOSAL_NOT_EDITABLE",
                details={"status": proposal.get("status")},
            )
        if proposal.get("kind") == ProposalKind.DELETE.value:
            raise ValidationAppError(
                "A deletion proposal cannot be edited; reject it and ask again."
            )
        candidate_id = proposal.get("candidate_id")
        if not candidate_id:
            raise ValidationAppError("This proposal has no editable candidate.")

        edits = payload.model_dump(exclude_unset=True)
        temporal = edits.pop("temporal", None)
        request = CandidateApproveRequest(
            **edits,
            temporal=TemporalInfo(**temporal) if temporal else None,
        )
        analysis = self.reasoning.analyze(candidate_id, request)
        candidate = self.candidates.get(candidate_id)
        decision = analysis.get("decision")
        duplicate = decision == DecisionType.REJECT.value
        changed = {
            "proposed": {
                "subject": candidate["subject"],
                "attribute": candidate["attribute"],
                "value": candidate["value"],
                "category": candidate["category"],
                "context": candidate.get("context", ""),
                "confidence": candidate.get("confidence", 0.8),
                "temporal": _temporal(candidate.get("temporal")),
            },
            "existing": [
                _summary(item) for item in analysis.get("matched_memories") or []
            ],
            "analysis": self._analysis_snapshot(analysis),
            "conflict_type": analysis.get("conflict_type"),
            "decision": decision,
            "explanation": analysis.get("explanation"),
            "requires_review": bool(analysis.get("requires_review")),
            "requires_confirmation": bool(analysis.get("requires_review")),
            "status": (
                ProposalStatus.DUPLICATE.value
                if duplicate
                else ProposalStatus.PENDING.value
            ),
            "message": DUPLICATE_MESSAGE if duplicate else None,
        }
        updated = self.repository.update_proposal(proposal_id, changed)
        return self.serialize(updated or proposal)

    # ------------------------------------------------------------------ rejection
    def reject(
        self, proposal_id: str, payload: ProposalRejectRequest | None = None
    ) -> dict[str, Any]:
        proposal = self.get(proposal_id)
        if proposal.get("status") != ProposalStatus.PENDING.value:
            raise InvalidStateError(
                "This proposal was already resolved.",
                code="PROPOSAL_ALREADY_RESOLVED",
                details={"status": proposal.get("status")},
            )
        reason = payload.reason if payload else None
        candidate_id = proposal.get("candidate_id")
        if candidate_id:
            candidate = self.candidates.get(candidate_id)
            if candidate.get("status") == "pending_review":
                self.candidates.reject(
                    candidate_id, CandidateRejectRequest(reason=reason)
                )
        message = (
            "Proposal rejected. No memory was created or changed"
            + (f": {reason}." if reason else ".")
        )
        updated = self.repository.update_proposal(
            proposal_id,
            {
                "status": ProposalStatus.REJECTED.value,
                "resolved_at": utcnow(),
                "message": message,
            },
        )
        return {
            "proposal": self.serialize(updated or proposal),
            "message": message,
            "memory_id": None,
            "affected_memory_ids": [],
            "conflict_ids": [],
        }
