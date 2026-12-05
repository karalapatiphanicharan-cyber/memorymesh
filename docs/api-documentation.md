# API Documentation (Phases 3–8)

Base URL: `http://localhost:8000/api` · JSON only · UTC ISO-8601 timestamps ·
IDs are opaque prefixed strings (`mem_…`, `rel_…`, `cf_…`, `evt_…`, `hist_…`,
`src_…`). MongoDB `_id` is never exposed.

Swagger UI: `http://localhost:8000/docs` · OpenAPI: `http://localhost:8000/openapi.json`

---

## 1. Conventions

### Pagination

`?page=1&limit=20` (`page >= 1`, `1 <= limit <= 100`). List responses:

```json
{ "items": [], "total": 0, "page": 1, "limit": 20, "pages": 0 }
```

### Error envelope

```json
{
  "error": {
    "code": "MEMORY_NOT_FOUND",
    "message": "Memory 'mem_x' was not found",
    "details": null
  }
}
```

| Status | When | Codes |
| --- | --- | --- |
| 400 | Invalid operation (e.g. self-relation, reversed interval) | `VALIDATION_ERROR`, `SELF_RELATION` |
| 404 | Missing resource | `MEMORY_NOT_FOUND`, `RELATION_NOT_FOUND`, `CONFLICT_NOT_FOUND`, `EVENT_NOT_FOUND` |
| 409 | Duplicate or terminal state | `RELATION_EXISTS`, `CONFLICT_EXISTS`, `CONFLICT_STATE_INVALID` |
| 422 | Schema/query validation | `VALIDATION_ERROR` |
| 503 | Database unavailable or Mongo failure | `DATABASE_UNAVAILABLE`, `DATABASE_ERROR` |
| 500 | Unexpected error (details logged only) | `INTERNAL_ERROR` |

### Enumerations

| Field | Values |
| --- | --- |
| memory `status` | `current`, `historical`, `disputed`, `archived` |
| memory `category` | `Education`, `Skills`, `Work`, `Projects`, `Preferences`, `Personal`, `Goals` |
| `relation_type` | `RELATED_TO`, `SUPERSEDES`, `CONTRADICTS`, `DERIVED_FROM`, `UPDATES` |
| conflict `status` | `pending`, `resolved`, `disputed`, `rejected` |
| conflict `conflict_type` | `contradiction`, `refinement`, `negation`, `supersede`, `duplicate` |
| conflict resolution | `REPLACE`, `MODIFY`, `COEXIST`, `REJECT` |
| `event_type` | `CREATED`, `UPDATED`, `REPLACED`, `CONFLICT_DETECTED`, `CONFLICT_RESOLVED`, `ARCHIVED` |

### Validation rules

- `subject`, `attribute`, `value` are required and non-empty.
- `confidence` is a float in `[0, 1]`.
- `valid_to` must not precede `valid_from` (422).
- Unknown body fields are rejected (422); unknown query values are rejected (422).
- `source` is a short label (`Conversation`, `Manual entry`, `Document import`, …).
- Enums are validated server-side; invalid values never reach MongoDB.

---

## 2. Health

### `GET /api/health`

Application status and database connectivity are reported separately. Returns
`200` even when the database is down, so the failure is observable.

```json
{
  "status": "ok",
  "service": "MemoryMesh API",
  "version": "3.0.0",
  "environment": "development",
  "timestamp": "2026-12-01T12:00:00Z",
  "database": {
    "connected": true,
    "database": "memorymesh",
    "latency_ms": 1.07,
    "error": null
  }
}
```

`status` is `degraded` when `database.connected` is false. Data routes then
return `503 DATABASE_UNAVAILABLE`.

---

## 3. Memories

### `POST /api/memories` → `201`

```json
{
  "subject": "User",
  "attribute": "Location",
  "value": "Berlin, Germany",
  "category": "Personal",
  "context": "Relocation conversation.",
  "confidence": 0.96,
  "source": "Conversation",
  "valid_from": "2026-09-01T00:00:00Z",
  "valid_to": null,
  "status": "current"
}
```

Only `subject`, `attribute`, `value`, `category` are strictly required;
`confidence` defaults to `0.8`, `source` to `Manual entry`, `status` to `current`.
`status` is an accepted extension so the Explorer form can create historical or
archived records.

Side effects: a `memory_sources` record, one `memory_history` row
(`change_type: CREATED`) and one `CREATED` event. The response contains
`memory_id`, `source_id`, timestamps and the stored fields.

### `GET /api/memories`

| Param | Type | Notes |
| --- | --- | --- |
| `page`, `limit` | int | bounded pagination |
| `search` | string | case-insensitive across subject, attribute, value, context, memory_id |
| `category` | enum | exact match |
| `status` | enum | exact match |
| `source` | string | exact match |
| `date_from`, `date_to` | date (`YYYY-MM-DD`) | filters `updated_at`, inclusive |
| `sort_by` | `updated_at` \| `created_at` \| `confidence` \| `attribute` \| `subject` | default `updated_at` |
| `sort_order` | `asc` \| `desc` | default `desc` |

### `GET /api/memories/stats`

```json
{ "total": 29, "current": 21, "historical": 4, "disputed": 2, "archived": 2 }
```

### `GET /api/memories/{memory_id}`

Returns one memory or `404 MEMORY_NOT_FOUND`.

### `PUT /api/memories/{memory_id}`

Partial update (`MemoryUpdate`). At least one field is required. Accepted:
`subject`, `attribute`, `value`, `category`, `context`, `confidence`, `source`,
`source_id`, `valid_from`, `valid_to`, `status`.

The previous document is snapshotted in `memory_history`; the audit event is
`REPLACED` when the value changes, otherwise `UPDATED`. Moving a memory to
`historical`/`archived` closes `valid_to`; moving it to `current` clears it.
Historical rows are never silently overwritten.

### `DELETE /api/memories/{memory_id}` → `200` (soft delete)

```json
{
  "success": true,
  "message": "Memory archived. The record, its history and its relationships are retained for audit.",
  "id": "mem_…"
}
```

Idempotent. Sets `status: archived`, closes `valid_to`, writes history and an
`ARCHIVED` event, and keeps relationships so graph references remain valid.

### `GET /api/memories/{memory_id}/history`

Chronological snapshots:

```json
{
  "memory_id": "mem_…",
  "memory": { "memory_id": "mem_…", "...": "current document" },
  "history": [
    {
      "history_id": "hist_…",
      "memory_id": "mem_…",
      "previous_data": null,
      "updated_data": { "value": "Python", "...": "..." },
      "change_type": "CREATED",
      "reason": "Memory created through the API.",
      "changed_at": "2026-12-01T12:00:00Z"
    }
  ]
}
```

`change_type`: `CREATED`, `UPDATED`, `REPLACED`, `ARCHIVED`,
`CONFLICT_RESOLUTION`.

### `GET /api/memories/{memory_id}/events`

Paginated audit events for one memory (same item shape as `/api/events`).

---

## 4. Relationships

### `POST /api/relations` → `201`

```json
{
  "source_memory_id": "mem_02K4F91",
  "target_memory_id": "mem_03R7T20",
  "relation_type": "SUPERSEDES"
}
```

Validation: both memories must exist (`404`), IDs must differ (`400
SELF_RELATION`), the type must be valid (`422`), and the same
source/target/type cannot be stored twice (`409 RELATION_EXISTS`). These are
explicit relationships only — Phase 3 does not infer them.

### `GET /api/relations`

Filters: `source_memory_id`, `target_memory_id`, `relation_type`, pagination.

### `GET /api/relations/{relation_id}` · `DELETE /api/relations/{relation_id}`

Deleting returns `{ "success": true, "message": "Relationship deleted.", "id": "rel_…" }`;
the relation is removed physically because relationships are not audit records.

---

## 5. Conflicts

### `POST /api/conflicts` → `201`

```json
{
  "old_memory_id": "mem_20U4K18",
  "new_memory_id": "mem_27B4J15",
  "conflict_type": "refinement",
  "explanation": "Both describe the sleep window; the new value is more specific.",
  "suggested_action": "MODIFY",
  "confidence": 0.68
}
```

Both memories must exist. A second **open** conflict for the same pair returns
`409 CONFLICT_EXISTS`. Creating a conflict writes a `CONFLICT_DETECTED` event on
the incoming memory. Conflicts are supplied by clients; detection is a later
phase.

### `GET /api/conflicts`

Filters: `status`, `conflict_type`, `date_from`, `date_to`, pagination. Sorted by
`created_at` descending. Responses include `detected_at` as an alias of
`created_at`, plus `confidence`, `resolution`, `reviewed_by`, `resolved_at`.

### `GET /api/conflicts/stats`

```json
{ "total": 6, "pending": 1, "resolved": 3, "disputed": 1, "rejected": 1 }
```

### `GET /api/conflicts/{conflict_id}`

### `PATCH /api/conflicts/{conflict_id}`

Reviewer commands:

```json
{ "action": "resolve", "resolution": "REPLACE", "note": "Accepted." }
{ "action": "dispute" }
{ "action": "reject", "note": "Not credible." }
```

`resolution` is required for `resolve` and forbidden otherwise (`422`).
Closed conflicts (`resolved`, `rejected`) are terminal → `409
CONFLICT_STATE_INVALID`.

Semantics applied to the two memories (with history + audit events):

| Command | Memory effect | Conflict effect |
| --- | --- | --- |
| `resolve` + `REPLACE` | incoming becomes `current`; previous becomes `historical` with `valid_to`; `SUPERSEDES` relation ensured | `resolved`, `resolution: REPLACE`, `resolved_at`, `reviewed_by: reviewer` |
| `resolve` + `COEXIST` | incoming becomes `current`; previous untouched | `resolved`, `resolution: COEXIST` |
| `resolve` + `MODIFY` | existing memory takes the incoming value/context/higher confidence; incoming archived | `resolved`, `resolution: MODIFY` |
| `reject` | incoming archived | `rejected`, `resolution: REJECT` |
| `dispute` | incoming `disputed` | `disputed`, no `resolved_at` |

Response:

```json
{
  "conflict": { "conflict_id": "cf_…", "status": "resolved", "...": "..." },
  "message": "Accepted update. “23:00 – 06:30” is current; “23:30 – 07:00” is kept as history.",
  "affected_memory_ids": ["mem_20U4K18", "mem_27B4J15"]
}
```

---

## 6. Events / timeline

### `GET /api/events`

| Param | Notes |
| --- | --- |
| `event_type` | one of the event enum |
| `memory_id` | events for one memory |
| `date_from`, `date_to` | filters `timestamp`, inclusive |
| `sort` | `asc` \| `desc` (default `desc`) |
| pagination | bounded |

### `GET /api/events/{event_id}`

Events are append-only: `PUT`, `PATCH` and `DELETE` on this path return `405`.

---

## 7. Graph

### `GET /api/graph?category=Personal&status=current&relation_type=SUPERSEDES&include_semantic=true`

Optional filters: `category`, `status`, `relation_type`. Semantic suggestions
are **opt-in** (`include_semantic`, default `false`) and use
`GRAPH_SEMANTIC_THRESHOLD` unless `semantic_threshold` is supplied. Suggested
edges carry `"suggested": true`, `"relation_type": "RELATED_TO"` and a
`similarity_score`; they are never persisted and never create `CONTRADICTS` or
`SUPERSEDES`.

Returns the React Flow payload computed from stored memories, relationships and
open conflicts (no synthetic records):

```json
{
  "nodes": [
    {
      "id": "mem_02K4F91",
      "type": "memory",
      "position": { "x": 340, "y": 0 },
      "data": {
        "kind": "memory",
        "label": "User · Location",
        "attribute": "Location",
        "value": "Berlin, Germany",
        "status": "current",
        "category": "Personal",
        "confidence": 0.96,
        "memoryId": "mem_02K4F91",
        "updatedAt": "2026-09-04T10:02:00Z"
      }
    }
  ],
  "edges": [
    {
      "id": "rel_001",
      "source": "mem_02K4F91",
      "target": "mem_03R7T20",
      "label": "Supersedes",
      "type": "smoothstep",
      "relation_type": "SUPERSEDES"
    }
  ]
}
```

Node kinds: `entity` (one per distinct subject), `memory`, `conflict` (only
open conflicts, status `pending` or `disputed`). Layout is deterministic
(entity column, then current, historical, disputed/archived, conflict column).
Edges whose endpoint is filtered out are dropped.

---

## 8. Analytics

### `GET /api/analytics/dashboard`

```json
{
  "total_memories": 29,
  "current_memories": 21,
  "historical_memories": 4,
  "disputed_memories": 2,
  "archived_memories": 2,
  "total_conflicts": 6,
  "pending_conflicts": 1,
  "resolved_conflicts": 3,
  "category_distribution": [{ "category": "Education", "count": 5 }],
  "status_distribution": [{ "status": "current", "count": 21 }],
  "seven_day_activity": [{ "date": "2026-12-01", "created": 0, "updated": 0 }],
  "recent_activity": [
    {
      "event_id": "evt_…",
      "memory_id": "mem_…",
      "event_type": "UPDATED",
      "summary": "User · Learning: Python",
      "timestamp": "2026-11-28T18:02:00Z"
    }
  ],
  "recent_memories": [],
  "trends": { "total": 0.0, "current": 0.0, "historical": 0.0, "conflicts": 0.0 }
}
```

All values are computed from MongoDB. An empty database returns zero counts,
empty `recent_*` arrays, the seven category/status buckets with `0`, and seven
zero activity points — never hardcoded demo numbers.

---

## 9. CORS

Allowed origins come from `FRONTEND_URL` (plus `FRONTEND_URLS` and loopback
aliases in development). `OPTIONS` preflight is supported for
GET/POST/PUT/PATCH/DELETE. Production configuration never uses `*`.

---

## 10. Phase 4 — extraction and candidate review

Full architecture, prompt rules and model setup:
[`ai-extraction-architecture.md`](ai-extraction-architecture.md).

### `POST /api/extraction/extract` · `/preview` · `/process`

```json
{ "text": "I know Python and Java.", "source_type": "user_input" }
```

`extract` and `preview` return candidates without saving them. `process` stores
each validated candidate in `memory_candidates` with `status: pending_review`.

```json
{
  "success": true,
  "extraction_method": "rules",
  "provider": "auto",
  "model": null,
  "fallback_used": true,
  "candidate_count": 2,
  "candidates": [
    {
      "candidate_id": "CAND-1E2C8AF5",
      "subject": "User",
      "attribute": "Programming Language",
      "value": "Python",
      "category": "Skills",
      "context": "technical skills",
      "source_text": "I know Python and Java.",
      "source_type": "user_input",
      "confidence": 0.9,
      "extraction_method": "rules",
      "temporal": { "valid_from": null, "valid_to": null, "temporal_expression": null },
      "status": "pending_review",
      "created_at": "2026-12-01T13:11:46Z",
      "reviewed_at": null,
      "memory_id": null,
      "rejection_reason": null
    }
  ],
  "warnings": ["Ollama is not reachable at http://localhost:11434.", "Used the deterministic rule fallback instead."],
  "insufficient": false,
  "message": null
}
```

`extraction_method` is `ollama` or `rules`. `fallback_used` is true when the
provider was asked to use a model but rules ran. `insufficient` is true when no
supported fact was found; `message` then explains what to try.

### `GET /api/extraction/status`

```json
{
  "provider": "auto",
  "active_provider": "rules",
  "model": "llama3.2:3b",
  "ollama_available": false,
  "model_available": false,
  "fallback_available": true,
  "timeout_seconds": 30.0,
  "models": [],
  "message": "Ollama is not reachable at http://localhost:11434. Extraction uses the deterministic rule fallback; install and start Ollama for free-form messages."
}
```

### `GET /api/candidates?status=pending_review&category=Skills&page=1&limit=20`

Standard page envelope. `status` accepts `pending_review`, `approved`,
`rejected`; `category` accepts the ten categories.

### `GET /api/candidates/{candidate_id}`

`404 CANDIDATE_NOT_FOUND` when missing.

### `POST /api/candidates/{candidate_id}/approve`

Optional reviewer edits; omitted fields keep the candidate value:

```json
{
  "subject": "User",
  "attribute": "Programming Language",
  "value": "Python 3.13",
  "category": "Skills",
  "context": "technical skills",
  "confidence": 0.95,
  "temporal": { "valid_from": null, "valid_to": null, "temporal_expression": null }
}
```

Response:

```json
{
  "candidate": { "candidate_id": "CAND-…", "status": "approved", "memory_id": "mem_…" },
  "memory": { "memory_id": "mem_…", "value": "Python 3.13", "source": "Conversation", "status": "current" }
}
```

Effects: memory created through the memory service, `CREATED` history snapshot,
audit event naming the candidate, `memory_sources` provenance row
(`source_type: extraction_candidate`, original sentence), candidate marked
approved with `reviewed_at`/`memory_id`. A second approval returns
`409 CANDIDATE_ALREADY_REVIEWED`; a rejected candidate returns the same code.

### `POST /api/candidates/{candidate_id}/reject`

```json
{ "reason": "Not a stable fact" }
```

Returns the rejected candidate. No memory is created; the candidate is retained
for audit.

### Extraction errors

| Status | Code | When |
| --- | --- | --- |
| 400 | `VALIDATION_ERROR` | approval edits fail candidate validation |
| 404 | `CANDIDATE_NOT_FOUND` | unknown candidate id |
| 409 | `CANDIDATE_ALREADY_REVIEWED` | approve/reject a non-pending candidate |
| 422 | `VALIDATION_ERROR` | invalid body/query (empty text, >4000 chars, extra fields) |
| 503 | `EXTRACTION_UNAVAILABLE` | model unavailable and fallback disabled |

---

## 11. Phase 5 — conflict reasoning

Architecture and decision policy:
[`conflict-resolution-architecture.md`](conflict-resolution-architecture.md).

### `POST /api/reasoning/analyze/{candidate_id}`

Optional body applies reviewer edits before analysis:

```json
{ "value": "Berlin", "temporal": { "valid_from": "2026-06-01T00:00:00Z" } }
```

Does not create or modify a memory. Persists the analysis on the candidate.

```json
{
  "candidate_id": "CAND-1234ABCD",
  "decision": "REPLACE",
  "confidence": 0.92,
  "requires_review": false,
  "review_status": "auto_ready",
  "resolution_status": "unresolved",
  "explanation": "“Hyderabad” and “Berlin” describe the same location …",
  "conflict_type": "supersede",
  "matched_memories": [
    {
      "memory_id": "mem_…",
      "value": "Hyderabad",
      "attribute": "Location",
      "status": "current",
      "score": 0.95,
      "reasons": ["same subject", "same normalized attribute", "different context"]
    }
  ],
  "affected_memory_ids": ["mem_…"],
  "temporal": {
    "relation": "transition",
    "sufficient": true,
    "expression": "in June 2026",
    "new_valid_from": "2026-06-01T00:00:00Z",
    "old_valid_to": "2026-06-01T00:00:00Z",
    "reasons": ["candidate supplies a start date for the new value"]
  },
  "factors": {},
  "review_questions": [],
  "analyzed_at": "2026-12-01T13:00:00Z",
  "resolved_at": null,
  "memory_id": null
}
```

`decision` is exactly one of `REPLACE`, `MODIFY`, `COEXIST`, `REJECT`.
`NEEDS_REVIEW` is represented by `requires_review: true` /
`review_status: "needs_review"`.

### `GET /api/reasoning/{candidate_id}`

Returns the stored analysis. `404 REASONING_NOT_FOUND` until analyzed.

### `GET /api/reasoning/review?page=1&limit=20`

Page envelope of analyses with `review_status: "needs_review"` and no resolution.

### `POST /api/reasoning/resolve/{candidate_id}`

```json
{ "decision": "REPLACE", "note": "Confirmed move" }
```

The decision body is optional for `auto_ready` cases. For `needs_review`, omitting
it returns `409 REVIEW_REQUIRED`; provide `decision` to apply a chosen operation.

Response:

```json
{
  "analysis": { "...": "updated analysis" },
  "candidate": { "candidate_id": "CAND-…", "status": "approved", "memory_id": "mem_…" },
  "memory": { "memory_id": "mem_…", "value": "Berlin", "status": "current" },
  "affected_memory_ids": ["mem_old", "mem_new"],
  "conflict_ids": ["cf_…"],
  "message": "“Hyderabad” is now historical and “Berlin” is current."
}
```

For REJECT, `memory` is `null` and the candidate status is `rejected`.

### `POST /api/reasoning/{candidate_id}/confirm`

Same response as resolve. Confirms the proposed decision even when
`requires_review` is true; an optional `decision` overrides the proposal.

### `POST /api/reasoning/{candidate_id}/clarify`

```json
{ "clarification": "It changed last month." }
```

Appends the clarification, extracts any explicit date, clears the old analysis and
re-runs it. Returns the new analysis.

### Reasoning errors

| Status | Code | When |
| --- | --- | --- |
| 400 | `VALIDATION_ERROR` | stored/edited candidate is invalid |
| 404 | `CANDIDATE_NOT_FOUND` | unknown candidate |
| 404 | `REASONING_NOT_FOUND` | candidate has not been analyzed |
| 409 | `REVIEW_REQUIRED` | resolve called without a decision when review is required |
| 409 | `REASONING_IN_PROGRESS` | another resolution is applying |
| 409 | `REASONING_STATE_INVALID` | candidate is approved/rejected or not pending |
| 409 | `MATCHED_MEMORY_NOT_FOUND` | the matched record disappeared |
| 409 | `MEMORY_NOT_CURRENT` | REPLACE/MODIFY targets a non-current record |

`GET /api/conflicts` now also returns conflicts created by reasoning with
`decision_type`, `decision_explanation`, `decision_confidence`,
`requires_review` and `resolution_status` fields.

---

## 12. Phase 6 — embeddings

Architecture and threshold policy:
[`semantic-retrieval-architecture.md`](semantic-retrieval-architecture.md).

### `POST /api/embeddings/generate/{memory_id}?force=false`

Generates or refreshes one memory embedding. Without `force`, unchanged content
(`content_hash` and model match) returns `"status": "unchanged"` and performs no
model work.

```json
{
  "memory_id": "mem_02K4F91",
  "status": "created",
  "model_name": "sentence-transformers/all-MiniLM-L6-v2",
  "embedding_dimension": 384,
  "content_hash": "9f2c…",
  "updated_at": "2026-12-03T11:22:05Z"
}
```

`404 MEMORY_NOT_FOUND` for an unknown memory. Model failures return `503
EMBEDDING_UNAVAILABLE` with a safe `reason` in `details`.

### `POST /api/embeddings/backfill`

```json
{ "force": false, "limit": 500 }
```

Bounded to 2,000 memories per call. Per-memory failures do not abort the batch:

```json
{
  "processed": 29,
  "created": 29,
  "updated": 0,
  "unchanged": 0,
  "failed": 0,
  "errors": [],
  "model_name": "sentence-transformers/all-MiniLM-L6-v2",
  "embedding_dimension": 384
}
```

Use `force: true` after changing the model or the embedded-text format.

### `GET /api/embeddings/status`

```json
{
  "model_name": "sentence-transformers/all-MiniLM-L6-v2",
  "embedding_dimension": 384,
  "device": "cpu",
  "memories_total": 29,
  "memories_embedded": 29,
  "memories_missing": 0,
  "memories_stale": 0,
  "orphaned_records": 0,
  "model": { "loaded": true, "dimension": 384, "error": null }
}
```

`stale` means the stored hash/model no longer matches the memory content
(e.g. after a model change). `missing` means no embedding record exists.

---

## 13. Phase 6 — retrieval

### `POST /api/retrieval/search`

```json
{
  "query": "Where am I studying?",
  "top_k": 5,
  "category": "Education",
  "status": "current",
  "temporal_mode": "AUTO",
  "min_similarity": 0.3,
  "date_from": null,
  "date_to": null,
  "include_archived": false
}
```

Only `query` is required. Omitted `min_similarity`/`top_k` use server settings;
`top_k` is capped at 25. `category` is also inferred from the question when not
supplied. `date_from`/`date_to` require overlapping memory validity.

```json
{
  "query": "Where am I studying?",
  "results": [
    {
      "memory_id": "mem_07E5L17",
      "subject": "User",
      "category": "Education",
      "attribute": "Learning",
      "value": "Java",
      "context": "…",
      "status": "current",
      "confidence": 0.93,
      "validity": {
        "valid_from": "2026-11-19T…Z",
        "valid_to": null,
        "is_current": true,
        "is_historical": false,
        "known": true,
        "status": "current"
      },
      "source": {
        "source": "Conversation",
        "source_id": "src_…",
        "source_type": "extraction_candidate",
        "reference": "CAND-…",
        "source_text": "I am learning Java and Python."
      },
      "similarity_score": 0.3671,
      "ranking_score": 0.4471,
      "factors": { "semantic_similarity": 0.3671, "metadata_bonus": 0.08 }
    }
  ],
  "total": 1,
  "temporal_mode": "ALL",
  "interpretation": {
    "temporal_mode": "ALL",
    "category_hint": "Education",
    "ambiguous_temporal_query": false,
    "notes": ["No temporal cue was found; searching current and historical memories."],
    "top_k": 5,
    "similarity_threshold": 0.3,
    "candidates_considered": 29
  },
  "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
  "embedding_dimension": 384,
  "threshold": 0.3
}
```

`similarity_score` is cosine relevance and `ranking_score` adds a capped metadata
bonus. Neither is a probability; neither implies a contradiction.

### `POST /api/retrieval/answer`

```json
{ "question": "Where am I studying?", "top_k": 5, "use_llm": true }
```

Same filters as search, plus `use_llm` (default `true`). If Ollama is unavailable
the response is still `200`:

```json
{
  "question": "Where am I studying?",
  "answer": "Based on your stored memories: Learning: Java (current, education).",
  "answer_source": "retrieval_fallback",
  "evidence": [ { "memory_id": "mem_07E5L17", "value": "Java", "validity": {}, "source": {} } ],
  "confidence_note": "Retrieval-based answer assembled from 1 stored memory record(s); the local language model was not used. Similarity measures relevance, not truth or contradiction.",
  "memory_ids": ["mem_07E5L17"],
  "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
  "temporal_mode": "ALL"
}
```

`answer_source`: `ollama`, `retrieval_fallback` or `no_evidence`. With no match:

```json
{
  "answer": "I couldn't find enough relevant information in your stored memories to answer this question.",
  "answer_source": "no_evidence",
  "evidence": [],
  "memory_ids": []
}
```

No model is called in the no-evidence case, and unsupported personal facts are
never generated.

### Retrieval errors

| Status | Code | When |
| --- | --- | --- |
| 409 | `EMBEDDING_DIMENSION_MISMATCH` | stored vectors do not match the query model; run a forced backfill |
| 422 | `VALIDATION_ERROR` | empty/overlong query, invalid enum or date range |
| 503 | `EMBEDDING_UNAVAILABLE` | model missing/failed to load or encode |

---

## 14. Phase 6 — related memories

### `GET /api/memories/{memory_id}/related?limit=10&include_semantic=true&threshold=0.55`

```json
{
  "memory_id": "mem_08F2M35",
  "related": [
    {
      "memory_id": "mem_07E5L17",
      "subject": "User",
      "attribute": "Learning",
      "value": "Java",
      "category": "Education",
      "status": "current",
      "confidence": 0.93,
      "valid_from": "2026-11-19T…Z",
      "valid_to": null,
      "relation_type": "RELATED_TO",
      "suggested": true,
      "similarity_score": 0.8208
    }
  ],
  "total": 1,
  "threshold": 0.55,
  "semantic_enabled": true
}
```

Stored relationships appear first with `suggested: false`. Semantic suggestions
are deduplicated against stored pairs, never self-referencing, and never create
`CONTRADICTS`/`SUPERSEDES`. `404 MEMORY_NOT_FOUND` for an unknown memory.

---

## 15. Phase 7 — conversations and chat

Architecture, lifecycle and proposal policy:
[`conversational-chat-architecture.md`](conversational-chat-architecture.md).

A chat message is never stored as a permanent memory automatically. Extraction
and conflict analysis create a **proposal**; only its approval writes.

### Conversations

```
POST   /api/conversations
GET    /api/conversations?status=active&search=&page=1&limit=20
GET    /api/conversations/{conversation_id}
PATCH  /api/conversations/{conversation_id}
DELETE /api/conversations/{conversation_id}
GET    /api/conversations/{conversation_id}/messages?page=1&limit=20
GET    /api/conversations/{conversation_id}/proposals
```

`POST` accepts an optional `title`; the first meaningful user message otherwise
generates one. `PATCH` accepts `title` and/or `status` (`active`, `archived`).
Deleting removes the conversation and its messages only — memories, history and
audit events are untouched.

```json
{
  "conversation_id": "conv_…",
  "title": "Which university am I studying at?",
  "created_at": "2026-12-03T10:00:00Z",
  "updated_at": "2026-12-03T10:01:00Z",
  "last_message_at": "2026-12-03T10:01:00Z",
  "message_count": 2,
  "status": "active",
  "metadata": {},
  "last_message_preview": "Your stored memory indicates …"
}
```

Message history is chronological, bounded and hydrated with the **current**
proposal state:

```json
{
  "conversation": { "conversation_id": "conv_…" },
  "items": [
    {
      "message_id": "msg_…",
      "conversation_id": "conv_…",
      "role": "assistant",
      "content": "Your stored memory indicates …",
      "created_at": "2026-12-03T10:01:00Z",
      "response_status": "ok",
      "intent": "ASK_MEMORY",
      "citations": [
        {
          "memory_id": "mem_07E5L17",
          "category": "Education",
          "attribute": "University",
          "value": "Gitam University",
          "status": "current",
          "validity": { "valid_from": "…", "valid_to": null, "is_current": true },
          "source_text": "I study at Gitam University.",
          "snippet": "Education · University: Gitam University"
        }
      ],
      "memory_proposals": [],
      "metadata": {}
    }
  ],
  "total": 2,
  "page": 1,
  "limit": 20,
  "pages": 1
}
```

### `POST /api/chat/{conversation_id}/message`

```json
{
  "message": "I recently started learning Rust.",
  "client_message_id": "optional-idempotency-key",
  "temporal_mode": "AUTO",
  "use_llm": true
}
```

`message` is required (1–4000 characters). `client_message_id` makes a retried
turn idempotent; the stored reply is returned with `deduplicated: true`.

```json
{
  "conversation_id": "conv_…",
  "message_id": "msg_assistant",
  "user_message_id": "msg_user",
  "response": "I found 1 possible memory in that message. Review it below …",
  "intent": "ADD_MEMORY",
  "citations": [],
  "memory_proposals": [ { "proposal_id": "prop_…", "kind": "add", "status": "pending" } ],
  "requires_confirmation": false,
  "requires_clarification": false,
  "clarification_question": null,
  "answer_source": "not_applicable",
  "temporal_mode": null,
  "deduplicated": false
}
```

Intents: `ASK_MEMORY`, `ADD_MEMORY`, `UPDATE_MEMORY`, `DELETE_MEMORY`,
`GENERAL_CONVERSATION`, `CLARIFICATION`, `UNKNOWN`.

- `ASK_MEMORY` answers use Phase 6 retrieval and return real `citations`.
- `memory_proposals` carry the proposed fields, matched existing memories, the
  Phase 5 `decision`, conflict type, explanation, temporal analysis and
  `requires_review`.
- Deletion returns `requires_confirmation: true` and a `delete` proposal, or a
  clarification when the target is not decisive.
- General conversation has empty `citations` and `memory_proposals`.

### Proposal actions

```json
GET   /api/chat/proposals/{proposal_id}
PATCH /api/chat/proposals/{proposal_id}
POST  /api/chat/proposals/{proposal_id}/approve
POST  /api/chat/proposals/{proposal_id}/reject
```

`PATCH` body (reviewer edits; re-runs Phase 5 analysis):

```json
{ "subject": "User", "attribute": "Programming Language", "value": "Rust 1.90", "category": "Skills", "context": "learning", "confidence": 0.9 }
```

`approve` optionally overrides the analysed decision:

```json
{ "decision": "COEXIST", "note": "Confirmed in chat" }
```

```json
{
  "proposal": { "proposal_id": "prop_…", "status": "approved", "memory_id": "mem_…" },
  "message": "The new fact was stored as an independent current memory.",
  "memory_id": "mem_…",
  "affected_memory_ids": ["mem_…"],
  "conflict_ids": []
}
```

`reject` accepts an optional `reason`. No memory is created or changed.

### Chat errors

| Status | Code | When |
| --- | --- | --- |
| 404 | `CONVERSATION_NOT_FOUND` | unknown conversation or proposal |
| 404 | `CONVERSATION_ARCHIVED` | message to an archived conversation |
| 409 | `PROPOSAL_ALREADY_RESOLVED` | approve/reject a resolved proposal |
| 409 | `PROPOSAL_DUPLICATE` | approve an already-stored duplicate |
| 409 | `PROPOSAL_CANDIDATE_STATE` | underlying candidate already reviewed |
| 422 | `VALIDATION_ERROR` | empty/overlong message, empty edit, extra fields |
| 503 | `EMBEDDING_UNAVAILABLE` | retrieval needed for an answer or deletion match |

---

## 16. Phase 8 — health, readiness, status and HTTP controls

### `GET /health`

Liveness only. It does not touch MongoDB, the embedding model or Ollama, so it
stays fast during dependency failures.

```json
{ "status": "ok", "service": "MemoryMesh API", "version": "8.0.0", "environment": "production", "timestamp": "…" }
```

### `GET /ready`

Readiness for load balancers and hosting health checks. It pings MongoDB only and
never loads a model. Returns **200** when ready, **503** otherwise.

```json
{
  "status": "ready",
  "version": "8.0.0",
  "environment": "production",
  "timestamp": "…",
  "checks": { "database": { "connected": true, "latency_ms": 0.8 } }
}
```

### `GET /api/system/status`

Safe operational status for the UI and operators. It returns no credentials,
connection strings, filesystem paths or stack traces, and does not load the
embedding model.

```json
{
  "api": { "status": "ok", "version": "8.0.0", "environment": "production", "docs_enabled": true },
  "mode": "degraded",
  "degraded_reasons": ["The local LLM is unavailable; deterministic fallbacks are active."],
  "database": { "connected": true, "database": "memorymesh", "latency_ms": 0.8, "counts": { "memories": 29, "conversations": 3 } },
  "embeddings": { "available": true, "status": "configured", "model_name": "sentence-transformers/all-MiniLM-L6-v2", "device": "cpu", "loaded": false, "dimension": null },
  "llm": { "available": false, "provider": "rules", "configured_provider": "auto", "model": "llama3.2:3b", "fallback_available": true },
  "capabilities": {
    "memory_crud": true, "exact_search": true, "semantic_search": true,
    "ai_extraction": true, "llm_answers": false, "chat_proposals": true,
    "conversations": true, "graph": true
  },
  "timestamp": "…"
}
```

Modes: `full` (database + embeddings + LLM), `degraded` (database available, at
least one AI capability unavailable) and `offline` (database unavailable).

### HTTP controls

Every response includes:

- `X-Request-ID` (a valid client-supplied ID is echoed; otherwise one is generated)
- `X-Response-Time-ms`
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: no-referrer`
- `Permissions-Policy`
- `Cache-Control: no-store` on API routes

Additional failure codes:

| Status | Code | When |
| --- | --- | --- |
| 413 | `REQUEST_TOO_LARGE` | body exceeds `MAX_REQUEST_BYTES` |
| 429 | `RATE_LIMITED` | expensive-route limit reached; `Retry-After` is set |
| 400 | `INVALID_CONTENT_LENGTH` | malformed `Content-Length` |
| 503 | `DATABASE_UNAVAILABLE` | database not connected |

CORS allows only configured exact origins (`CORS_ORIGINS`, with legacy
`FRONTEND_URL` support); production rejects wildcards at startup. Interactive
docs (`/docs`, `/redoc`, `/openapi.json`) can be disabled with `DOCS_ENABLED=false`.
