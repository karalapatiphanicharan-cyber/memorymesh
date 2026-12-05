"""Execute a confirmed decision without destroying history.

Atlas replica sets support multi-document transactions. Standalone/local
MongoDB does not, so the same writes run with an explicit compensating rollback:
newly written documents are removed and updated memories are restored if any
step fails. Candidate claims prevent duplicate processing.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Callable

from pymongo.errors import OperationFailure
from pymongo.database import Database as MongoDatabase

from app.database.collections import (
    MEMORIES,
    MEMORY_CANDIDATES,
    MEMORY_CONFLICTS,
    MEMORY_EVENTS,
    MEMORY_HISTORY,
    MEMORY_RELATIONS,
    MEMORY_SOURCES,
)
from app.models.event import EventType
from app.models.memory import HistoryChangeType, MemoryStatus
from app.models.reasoning import DecisionType, ResolutionStatus, ReviewStatus
from app.reasoning.temporal_reasoner import _moment
from app.utils.exceptions import InvalidStateError
from app.utils.object_id import new_id, utcnow

_UNSUPPORTED_TRANSACTION_CODES = {20, 251, 303, 8000}


def _session_kw(session: Any) -> dict[str, Any]:
    return {"session": session} if session is not None else {}


class _Tracker:
    def __init__(self) -> None:
        self.memories: list[str] = []
        self.history: list[str] = []
        self.events: list[str] = []
        self.sources: list[str] = []
        self.relations: list[str] = []
        self.conflicts: list[str] = []
        self.old_snapshots: list[dict[str, Any]] = []
        self.candidate_snapshot: dict[str, Any] | None = None


class ResolutionEngine:
    def __init__(self, database: MongoDatabase) -> None:
        self.database = database
        self.memories = database[MEMORIES]
        self.candidates = database[MEMORY_CANDIDATES]
        self.history = database[MEMORY_HISTORY]
        self.events = database[MEMORY_EVENTS]
        self.sources = database[MEMORY_SOURCES]
        self.relations = database[MEMORY_RELATIONS]
        self.conflicts = database[MEMORY_CONFLICTS]

    # ------------------------------------------------------------------ public
    def execute(
        self,
        candidate: dict[str, Any],
        analysis: dict[str, Any],
        decision: DecisionType,
        note: str | None = None,
    ) -> dict[str, Any]:
        used_transaction, result = self._try_transaction(
            lambda session: self._apply(candidate, analysis, decision, note, session)
        )
        if used_transaction:
            return result

        self._tracker = _Tracker()
        try:
            return self._apply(candidate, analysis, decision, note, None)
        except Exception:
            self._rollback()
            raise

    def _try_transaction(
        self, operation: Callable[[Any], dict[str, Any]]
    ) -> tuple[bool, dict[str, Any] | None]:
        client = getattr(self.database, "client", None)
        if client is None or not hasattr(client, "start_session"):
            return False, None
        try:
            session = client.start_session()
        except Exception:
            return False, None

        with session:
            try:
                with session.start_transaction():
                    return True, operation(session)
            except (NotImplementedError, AttributeError):
                return False, None
            except OperationFailure as exc:
                if exc.code in _UNSUPPORTED_TRANSACTION_CODES:
                    return False, None
                raise

    # ------------------------------------------------------------------ apply
    def _apply(
        self,
        candidate: dict[str, Any],
        analysis: dict[str, Any],
        decision: DecisionType,
        note: str | None,
        session: Any,
    ) -> dict[str, Any]:
        self._tracker = _Tracker()
        self._tracker.candidate_snapshot = self.candidates.find_one(
            {"candidate_id": candidate["candidate_id"]}, **_session_kw(session)
        )
        now = utcnow()
        candidate_id = candidate["candidate_id"]
        temporal = analysis.get("temporal") or {}
        matched_ids = list(analysis.get("matched_memory_ids") or [])
        primary_id = matched_ids[0] if matched_ids else None
        primary = (
            self.memories.find_one({"memory_id": primary_id}, **_session_kw(session))
            if primary_id
            else None
        )
        if primary_id and primary is None:
            raise InvalidStateError(
                "The matched memory no longer exists; re-analyse the candidate.",
                code="MATCHED_MEMORY_NOT_FOUND",
            )

        if decision is DecisionType.REJECT:
            return self._reject(candidate, analysis, note, now, session)

        if decision is DecisionType.MODIFY:
            if primary is None:
                raise InvalidStateError(
                    "MODIFY requires a matched memory.", code="REASONING_STATE_INVALID"
                )
            if primary.get("status") != MemoryStatus.CURRENT.value:
                raise InvalidStateError(
                    "Only a current memory can be amended; choose COEXIST.",
                    code="MEMORY_NOT_CURRENT",
                )
            return self._modify(
                candidate, analysis, primary, note, now, session
            )

        if decision is DecisionType.REPLACE:
            if primary is None:
                raise InvalidStateError(
                    "REPLACE requires a matched memory.", code="REASONING_STATE_INVALID"
                )
            if primary.get("status") != MemoryStatus.CURRENT.value:
                raise InvalidStateError(
                    "Only a current memory can be superseded; choose COEXIST.",
                    code="MEMORY_NOT_CURRENT",
                )
            return self._replace(
                candidate, analysis, primary, temporal, note, now, session
            )

        return self._coexist(candidate, analysis, matched_ids, note, now, session)

    # --------------------------------------------------------------- decisions
    def _reject(
        self,
        candidate: dict[str, Any],
        analysis: dict[str, Any],
        note: str | None,
        now: datetime,
        session: Any,
    ) -> dict[str, Any]:
        candidate_id = candidate["candidate_id"]
        reason = note or analysis.get("explanation")
        self.candidates.update_one(
            {"candidate_id": candidate_id},
            {
                "$set": {
                    "status": "rejected",
                    "reviewed_at": now,
                    "rejection_reason": reason,
                    "decision_type": DecisionType.REJECT.value,
                    "decision_explanation": analysis.get("explanation"),
                    "decision_confidence": analysis.get("confidence"),
                    "requires_review": False,
                    "review_status": ReviewStatus.REJECTED.value,
                    "resolution_status": ResolutionStatus.REJECTED.value,
                    "resolved_at": now,
                }
            },
            **_session_kw(session),
        )
        return {
            "decision": DecisionType.REJECT,
            "memory": None,
            "affected_memory_ids": [],
            "conflict_ids": [],
            "message": (
                "Candidate rejected. Its text and audit information are retained "
                "and no memory was created."
            ),
        }

    def _replace(
        self,
        candidate: dict[str, Any],
        analysis: dict[str, Any],
        old: dict[str, Any],
        temporal: dict[str, Any],
        note: str | None,
        now: datetime,
        session: Any,
    ) -> dict[str, Any]:
        memory, source_id = self._create_memory(candidate, analysis, now, session)
        boundary = _moment(temporal.get("old_valid_to")) or now
        old_from = _moment(old.get("valid_from"))
        if old_from and boundary < old_from:
            boundary = now
        if boundary > now:
            boundary = now
        self._update_old(
            old,
            {
                "status": MemoryStatus.HISTORICAL.value,
                "valid_to": boundary,
                "updated_at": now,
            },
            HistoryChangeType.REPLACED,
            EventType.REPLACED,
            (
                f"Superseded by {memory['memory_id']} through the Phase 5 reasoning "
                f"engine. {analysis.get('explanation', '')}"
            ).strip(),
            now,
            session,
        )
        relation_id = self._ensure_relation(
            memory["memory_id"], old["memory_id"], "SUPERSEDES", now, session
        )
        conflict_id = self._record_conflict(
            analysis,
            DecisionType.REPLACE,
            old["memory_id"],
            memory["memory_id"],
            note,
            now,
            session,
        )
        resolved_event = self._event(
            memory["memory_id"],
            EventType.CONFLICT_RESOLVED,
            analysis.get("explanation") or "REPLACE applied by the reasoning engine.",
            old.get("value"),
            memory["value"],
            now,
            session,
        )
        self._tracker.events.append(resolved_event)
        self._mark_candidate_resolved(
            candidate["candidate_id"],
            DecisionType.REPLACE,
            analysis,
            memory["memory_id"],
            now,
            session,
        )
        return {
            "decision": DecisionType.REPLACE,
            "memory": memory,
            "affected_memory_ids": [old["memory_id"], memory["memory_id"]],
            "conflict_ids": [conflict_id] if conflict_id else [],
            "relation_ids": [relation_id] if relation_id else [],
            "message": (
                f"“{old.get('value')}” is now historical and “{memory['value']}” "
                "is current. The supersession link, history and audit event were recorded."
            ),
        }

    def _modify(
        self,
        candidate: dict[str, Any],
        analysis: dict[str, Any],
        old: dict[str, Any],
        note: str | None,
        now: datetime,
        session: Any,
    ) -> dict[str, Any]:
        source_note = self._source_note(candidate)
        context = (
            f"{old.get('context', '')} — Updated from candidate "
            f"{candidate['candidate_id']}: {source_note}"
        ).strip()[:2000]
        self._update_old(
            old,
            {
                "value": candidate["value"],
                "context": context,
                "confidence": max(
                    float(old.get("confidence", 0)), float(candidate["confidence"])
                ),
                "updated_at": now,
            },
            HistoryChangeType.UPDATED,
            EventType.UPDATED,
            (
                f"Candidate {candidate['candidate_id']} refined this memory with "
                f"“{candidate['value']}”. {analysis.get('explanation', '')}"
            ).strip(),
            now,
            session,
        )
        source_id = self._record_source(candidate, old["memory_id"], now, session)
        conflict_id = self._record_conflict(
            analysis,
            DecisionType.MODIFY,
            old["memory_id"],
            old["memory_id"],
            note,
            now,
            session,
        )
        self._mark_candidate_resolved(
            candidate["candidate_id"],
            DecisionType.MODIFY,
            analysis,
            old["memory_id"],
            now,
            session,
        )
        updated = self.memories.find_one(
            {"memory_id": old["memory_id"]}, **_session_kw(session)
        )
        return {
            "decision": DecisionType.MODIFY,
            "memory": self._strip(updated),
            "affected_memory_ids": [old["memory_id"]],
            "conflict_ids": [conflict_id] if conflict_id else [],
            "source_ids": [source_id],
            "message": (
                f"The existing memory was amended to “{candidate['value']}”. "
                "The previous snapshot and both sources are preserved."
            ),
        }

    def _coexist(
        self,
        candidate: dict[str, Any],
        analysis: dict[str, Any],
        matched_ids: list[str],
        note: str | None,
        now: datetime,
        session: Any,
    ) -> dict[str, Any]:
        memory, _ = self._create_memory(candidate, analysis, now, session)
        relation_ids = [
            relation_id
            for old_id in matched_ids
            if (
                relation_id := self._ensure_relation(
                    memory["memory_id"], old_id, "RELATED_TO", now, session
                )
            )
        ]
        conflict_id = None
        if matched_ids and analysis.get("conflict_type") in {
            "contradiction",
            "context_difference",
            "temporal_difference",
        }:
            conflict_id = self._record_conflict(
                analysis,
                DecisionType.COEXIST,
                matched_ids[0],
                memory["memory_id"],
                note,
                now,
                session,
            )
            resolved_event = self._event(
                memory["memory_id"],
                EventType.CONFLICT_RESOLVED,
                analysis.get("explanation")
                or "COEXIST applied; both facts remain valid.",
                None,
                memory["value"],
                now,
                session,
            )
            self._tracker.events.append(resolved_event)
        self._mark_candidate_resolved(
            candidate["candidate_id"],
            DecisionType.COEXIST,
            analysis,
            memory["memory_id"],
            now,
            session,
        )
        message = (
            "Both facts are kept as independently valid memories."
            if matched_ids
            else "The new fact was stored as an independent current memory."
        )
        return {
            "decision": DecisionType.COEXIST,
            "memory": memory,
            "affected_memory_ids": [*matched_ids, memory["memory_id"]],
            "conflict_ids": [conflict_id] if conflict_id else [],
            "relation_ids": relation_ids,
            "message": message,
        }

    # ---------------------------------------------------------------- helpers
    def _create_memory(
        self, candidate: dict[str, Any], analysis: dict[str, Any], now: datetime, session: Any
    ) -> tuple[dict[str, Any], str]:
        temporal = analysis.get("temporal") or {}
        candidate_temporal = candidate.get("temporal") or {}
        valid_from = (
            _moment(temporal.get("new_valid_from"))
            or _moment(candidate_temporal.get("valid_from"))
            or now
        )
        valid_to = _moment(temporal.get("new_valid_to")) or _moment(
            candidate_temporal.get("valid_to")
        )
        status = (
            MemoryStatus.HISTORICAL
            if valid_to and valid_to < now
            else MemoryStatus.CURRENT
        )
        memory_id = new_id("mem")
        source_id = new_id("src")
        context = (
            f"{candidate.get('context', '')} — {self._source_note(candidate)}"
        ).strip()[:2000]
        document = {
            "memory_id": memory_id,
            "subject": candidate["subject"],
            "attribute": candidate["attribute"],
            "value": candidate["value"],
            "category": str(candidate["category"]),
            "context": context,
            "confidence": float(candidate["confidence"]),
            "source": "Conversation",
            "source_id": source_id,
            "valid_from": valid_from,
            "valid_to": valid_to if status is MemoryStatus.HISTORICAL else None,
            "created_at": now,
            "updated_at": now,
            "status": status.value,
        }
        self.memories.insert_one(document, **_session_kw(session))
        self.sources.insert_one(
            {
                "source_id": source_id,
                "source_type": "extraction_candidate",
                "source_reference": candidate["candidate_id"],
                "candidate_id": candidate["candidate_id"],
                "memory_id": memory_id,
                "source_text": candidate["source_text"],
                "description": (
                    f"Candidate {candidate['candidate_id']} resolved by the reasoning engine"
                ),
                "created_at": now,
            },
            **_session_kw(session),
        )
        history = self._history(
            memory_id,
            HistoryChangeType.CREATED,
            None,
            document,
            "Memory created by an approved Phase 5 decision.",
            now,
            session,
        )
        event = self._event(
            memory_id,
            EventType.CREATED,
            f"Candidate {candidate['candidate_id']} resolved as {analysis.get('decision')}.",
            None,
            document["value"],
            now,
            session,
        )
        self._tracker.memories.append(memory_id)
        self._tracker.sources.append(source_id)
        self._tracker.history.append(history)
        self._tracker.events.append(event)
        return self._strip(document), source_id

    def _update_old(
        self,
        old: dict[str, Any],
        changes: dict[str, Any],
        history_type: HistoryChangeType,
        event_type: EventType,
        explanation: str,
        now: datetime,
        session: Any,
    ) -> None:
        raw = self.memories.find_one(
            {"memory_id": old["memory_id"]}, **_session_kw(session)
        )
        if raw is None:
            raise InvalidStateError(
                "The existing memory disappeared during resolution.",
                code="MATCHED_MEMORY_NOT_FOUND",
            )
        self._tracker.old_snapshots.append(raw)
        self.memories.update_one(
            {"memory_id": old["memory_id"]}, {"$set": changes}, **_session_kw(session)
        )
        updated = self.memories.find_one(
            {"memory_id": old["memory_id"]}, **_session_kw(session)
        )
        history_id = self._history(
            old["memory_id"],
            history_type,
            raw,
            updated,
            explanation,
            now,
            session,
        )
        event_id = self._event(
            old["memory_id"],
            event_type,
            explanation,
            raw.get("value"),
            updated.get("value"),
            now,
            session,
        )
        self._tracker.history.append(history_id)
        self._tracker.events.append(event_id)

    def _history(
        self,
        memory_id: str,
        change_type: HistoryChangeType,
        previous: dict[str, Any] | None,
        updated: dict[str, Any] | None,
        reason: str,
        now: datetime,
        session: Any,
    ) -> str:
        history_id = new_id("hist")
        self.history.insert_one(
            {
                "history_id": history_id,
                "memory_id": memory_id,
                "previous_data": self._strip(previous) if previous else None,
                "updated_data": self._strip(updated) if updated else None,
                "change_type": change_type.value,
                "reason": reason,
                "changed_at": now,
            },
            **_session_kw(session),
        )
        return history_id

    def _event(
        self,
        memory_id: str,
        event_type: EventType,
        explanation: str,
        previous_value: str | None,
        new_value: str | None,
        now: datetime,
        session: Any,
    ) -> str:
        event_id = new_id("evt")
        self.events.insert_one(
            {
                "event_id": event_id,
                "memory_id": memory_id,
                "event_type": event_type.value,
                "previous_value": previous_value,
                "new_value": new_value,
                "explanation": explanation,
                "source": "Conflict review",
                "timestamp": now,
            },
            **_session_kw(session),
        )
        return event_id

    def _record_source(
        self, candidate: dict[str, Any], memory_id: str, now: datetime, session: Any
    ) -> str:
        source_id = new_id("src")
        self.sources.insert_one(
            {
                "source_id": source_id,
                "source_type": "extraction_candidate",
                "source_reference": candidate["candidate_id"],
                "candidate_id": candidate["candidate_id"],
                "memory_id": memory_id,
                "source_text": candidate["source_text"],
                "description": (
                    f"Candidate {candidate['candidate_id']} amended an existing memory"
                ),
                "created_at": now,
            },
            **_session_kw(session),
        )
        self._tracker.sources.append(source_id)
        return source_id

    def _ensure_relation(
        self,
        source_id: str,
        target_id: str,
        relation_type: str,
        now: datetime,
        session: Any,
    ) -> str | None:
        if source_id == target_id:
            return None
        existing = self.relations.find_one(
            {
                "source_memory_id": source_id,
                "target_memory_id": target_id,
                "relation_type": relation_type,
            },
            **_session_kw(session),
        )
        if existing:
            return existing["relation_id"]
        relation_id = new_id("rel")
        self.relations.insert_one(
            {
                "relation_id": relation_id,
                "source_memory_id": source_id,
                "target_memory_id": target_id,
                "relation_type": relation_type,
                "created_at": now,
            },
            **_session_kw(session),
        )
        self._tracker.relations.append(relation_id)
        return relation_id

    def _record_conflict(
        self,
        analysis: dict[str, Any],
        decision: DecisionType,
        old_memory_id: str,
        new_memory_id: str,
        note: str | None,
        now: datetime,
        session: Any,
    ) -> str | None:
        if not old_memory_id or not new_memory_id or old_memory_id == new_memory_id:
            return None
        conflict_id = new_id("cf")
        self.conflicts.insert_one(
            {
                "conflict_id": conflict_id,
                "old_memory_id": old_memory_id,
                "new_memory_id": new_memory_id,
                "conflict_type": analysis.get("conflict_type", "contradiction"),
                "explanation": analysis.get("explanation"),
                "suggested_action": decision.value,
                "status": "resolved",
                "confidence": analysis.get("confidence", 0.5),
                "resolution": decision.value,
                "reviewed_by": "system",
                "note": note,
                "created_at": now,
                "resolved_at": now,
                "detected_at": now,
                "decision_type": decision.value,
                "decision_explanation": analysis.get("explanation"),
                "decision_confidence": analysis.get("confidence"),
                "requires_review": False,
                "resolution_status": ResolutionStatus.RESOLVED.value,
            },
            **_session_kw(session),
        )
        self._tracker.conflicts.append(conflict_id)
        return conflict_id

    def _mark_candidate_resolved(
        self,
        candidate_id: str,
        decision: DecisionType,
        analysis: dict[str, Any],
        memory_id: str,
        now: datetime,
        session: Any,
    ) -> None:
        self.candidates.update_one(
            {"candidate_id": candidate_id},
            {
                "$set": {
                    "status": "approved",
                    "reviewed_at": now,
                    "memory_id": memory_id,
                    "decision_type": decision.value,
                    "decision_explanation": analysis.get("explanation"),
                    "decision_confidence": analysis.get("confidence"),
                    "requires_review": False,
                    "review_status": ReviewStatus.RESOLVED.value,
                    "resolution_status": ResolutionStatus.RESOLVED.value,
                    "resolved_at": now,
                    "affected_memory_ids": analysis.get("affected_memory_ids", []),
                }
            },
            **_session_kw(session),
        )

    @staticmethod
    def _source_note(candidate: dict[str, Any]) -> str:
        source_type = str(candidate.get("source_type", "user_input")).replace("_", " ")
        return f"Source ({source_type}): “{candidate['source_text']}”"

    @staticmethod
    def _strip(document: dict[str, Any] | None) -> dict[str, Any] | None:
        if document is None:
            return None
        return {key: value for key, value in document.items() if key != "_id"}

    # --------------------------------------------------------------- rollback
    def _rollback(self) -> None:
        for conflict_id in self._tracker.conflicts:
            self.conflicts.delete_one({"conflict_id": conflict_id})
        for relation_id in self._tracker.relations:
            self.relations.delete_one({"relation_id": relation_id})
        for source_id in self._tracker.sources:
            self.sources.delete_one({"source_id": source_id})
        for history_id in self._tracker.history:
            self.history.delete_one({"history_id": history_id})
        for event_id in self._tracker.events:
            self.events.delete_one({"event_id": event_id})
        for memory_id in self._tracker.memories:
            self.memories.delete_one({"memory_id": memory_id})
        for snapshot in self._tracker.old_snapshots:
            self.memories.replace_one(
                {"memory_id": snapshot["memory_id"]}, snapshot
            )
        if self._tracker.candidate_snapshot:
            self.candidates.replace_one(
                {"candidate_id": self._tracker.candidate_snapshot["candidate_id"]},
                self._tracker.candidate_snapshot,
            )
