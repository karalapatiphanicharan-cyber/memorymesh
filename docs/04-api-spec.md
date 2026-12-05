# 04 — API Specification

Base URL: `/api/v1` · JSON only · UTC ISO-8601 · IDs are strings.

Auth: none for the hackathon; all requests resolve to the demo user from config (`X-User-Id` override allowed in `DEV=true`). Every query is scoped by `user_id` server-side — never from a request body.

---

## 1. Conventions

**Error envelope**

```json
{ "error": { "code": "MEMORY_NOT_FOUND", "message": "Memory not found", "details": null } }
```

Codes: `VALIDATION_ERROR` (422), `MEMORY_NOT_FOUND` (404), `CONFLICT_NOT_FOUND` (404), `EXTRACTION_FAILED` (502), `LLM_UNAVAILABLE` (503), `EMBEDDING_FAILED` (500), `CONFLICT_STATE_INVALID` (409), `RATE_LIMITED` (429), `INTERNAL_ERROR` (500).

**Pagination**

```
?page=1&page_size=25          → { "items": [...], "page": 1, "page_size": 25, "total": 143, "has_next": true }
```

`page_size` max 100. Sort keys are whitelisted per endpoint.

---

## 2. Endpoint summary

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness, DB ping, embedder warm state |
| GET | `/stats` | Dashboard KPIs and chart series |
| POST | `/sessions` | Create a conversation session |
| GET | `/sessions/{id}` | Session with messages |
| POST | `/ingest` | Text → extraction → conflict resolution → storage |
| POST | `/ingest/batch` | Multiple turns in one session, ordered |
| GET | `/memories` | Filter/sort/paginate memories |
| POST | `/memories` | Manual memory (bypasses LLM extraction, still dedupes) |
| GET | `/memories/{id}` | Memory + provenance + links |
| PATCH | `/memories/{id}` | User edit (creates a version, recomputes embedding) |
| DELETE | `/memories/{id}` | Soft archive |
| GET | `/memories/{id}/history` | Version timeline + audit events |
| GET | `/memories/{id}/relations` | Edges touching this memory |
| POST | `/search` | Hybrid retrieval with `as_of` and citations |
| POST | `/ask` | Retrieval + answer generation (stretch) |
| GET | `/conflicts` | Conflict list by status/action |
| GET | `/conflicts/{id}` | Conflict detail with evidence |
| POST | `/conflicts/{id}/resolve` | Manual override to any action |
| GET | `/timeline` | Chronological memory changes |
| GET | `/graph` | Nodes + edges for React Flow |
| GET | `/graph/clusters` | Topic clusters + bridge memories |

---

## 3. Detailed contracts

### 3.1 `POST /ingest`

The core write endpoint.

```json
{
  "text": "I moved to Berlin last month. I still work remotely for Acme.",
  "session_id": "s_8f2a",
  "message_id": null,
  "speaker": "user",
  "asserted_at": "2025-10-04T09:12:00Z",
  "auto_apply": true
}
```

`auto_apply: false` runs extraction + detection and returns proposals **without writing** (used by the UI preview mode).

**200**

```json
{
  "session_id": "s_8f2a",
  "message_id": "m_3c1b",
  "extraction": { "candidates": 2, "model": "extraction-model-id", "duration_ms": 1840 },
  "outcomes": [
    {
      "candidate": {
        "content": "User lives in Berlin",
        "subject": "user",
        "predicate": "lives_in",
        "object": "Berlin",
        "memory_type": "fact",
        "confidence": 0.88
      },
      "resolution": "REPLACE",
      "memory_id": "665f...",
      "related_memory_ids": ["665e..."],
      "conflict_id": "6660...",
      "confidence": 0.91,
      "rationale": "Newer statement supersedes the previous city of residence.",
      "applied": true
    },
    {
      "candidate": { "content": "User works remotely for Acme", "predicate": "works_for", "object": "Acme" },
      "resolution": "NOOP",
      "memory_id": "6661...",
      "related_memory_ids": [],
      "conflict_id": null,
      "confidence": 0.84,
      "rationale": "New predicate for this subject; stored as an additional active memory.",
      "applied": true
    }
  ],
  "rejected_candidates": 0,
  "duration_ms": 2410
}
```

`resolution` ∈ `REPLACE | MODIFY | COEXIST | REJECT | NOOP`. `NOOP` = no conflict existed (new fact, duplicate skipped, or pure addition); it is not one of the four conflict actions.

Errors: `422` empty/too-long text (> 8 000 chars), `502` extraction could not produce valid JSON after one retry.

### 3.2 `POST /search`

```json
{
  "query": "Where does the user live?",
  "as_of": "2025-05-01T00:00:00Z",
  "include_history": false,
  "scope": "personal",
  "memory_types": ["fact", "preference"],
  "k": 8,
  "min_similarity": 0.25,
  "expand_relations": true
}
```

**200**

```json
{
  "query": "Where does the user live?",
  "as_of": "2025-05-01T00:00:00Z",
  "hits": [
    {
      "memory_id": "665e...",
      "content": "User lives in Bangalore",
      "predicate": "lives_in",
      "object": "Bangalore",
      "status": "superseded",
      "valid_from": "2024-02-01T00:00:00Z",
      "valid_to": "2025-09-15T00:00:00Z",
      "score": 0.87,
      "score_parts": { "similarity": 0.79, "recency": 0.94, "confidence": 0.82, "importance": 0.5, "scope": 1.0 },
      "provenance": { "session_id": "s_1a2b", "message_id": "m_77", "raw_text": "I live in Bangalore." }
    }
  ],
  "context": "[current facts]\n- User lives in Berlin ...",
  "took_ms": 118
}
```

### 3.3 `GET /memories`

Query params: `q` (substring on content/object), `status`, `memory_type`, `scope`, `predicate`, `subject`, `as_of`, `include_history`, `sort` (`updated_at|created_at|confidence|importance`), `order`, `page`, `page_size`.

**200** → paginated `MemoryRead[]`, each with `source` summary, `confidence`, `version`, `superseded_by`, and `conflict_count`.

### 3.4 `POST /memories` (manual)

```json
{ "content": "User's birthday is March 3", "subject": "user", "predicate": "birthday",
  "object": "1996-03-03", "memory_type": "fact", "confidence": 0.95, "scope": "personal" }
```

Missing `predicate`/`object` → one extraction call to normalize. Still runs dedupe + conflict resolution (no auto-overwrite without a decision record).

### 3.5 `PATCH /memories/{id}`

```json
{ "object": "Potsdam", "confidence": 1.0, "importance": 0.7, "tags": ["home"] }
```

Allowed fields: `object`, `content` (re-derived), `memory_type`, `scope`, `confidence`, `importance`, `tags`. Creates `version + 1`, recomputes embedding and `dedupe_key`, writes audit event `action_applied` with `actor: user`. Immutable: `subject`/`predicate` (delete + create instead), `source`, `created_at`.

### 3.6 `GET /memories/{id}/history`

```json
{
  "memory_id": "665f...",
  "current": { /* MemoryRead */ },
  "versions": [ { "version": 2, "change": {...}, "created_at": "..." },
                { "version": 1, "change": {...}, "created_at": "..." } ],
  "audit": [ { "event": "conflict_detected", "action": "REPLACE", "created_at": "..." } ]
}
```

### 3.7 `GET /conflicts`

Params: `status` (`auto_resolved|pending_review|overridden|all`), `action`, `page`, `page_size`. **200** → paginated conflicts with joined memory summaries.

### 3.8 `POST /conflicts/{id}/resolve`

```json
{ "action": "COEXIST", "scope_assignments": { "665f...": { "type": "work" } }, "note": "Home vs office." }
```

Rules: `COEXIST` requires distinct scopes for the conflicting memories (or a `scope` argument) → `409 CONFLICT_STATE_INVALID` otherwise. Resolving a `REPLACE` that was already applied is not silently reverted: the endpoint creates compensating versions and marks the conflict `overridden`.

**200** → updated conflict + affected memories + `audit_event_id`.

### 3.9 `GET /timeline`

Params: `subject`, `predicate`, `from`, `to`, `group_by` (`day|week`). Returns events sorted ascending:

```json
{ "events": [ { "at": "...", "type": "action_applied", "action": "REPLACE",
                "memory_id": "...", "summary": "lives_in: Bangalore → Berlin" } ] }
```

### 3.10 `GET /graph`

Params: `focus` (memory id), `depth` (1–3, default 1), `status` (`active|all`), `max_nodes` (default 250, cap 500), `types` (edge filter).

```json
{
  "nodes": [ { "id": "665f...", "label": "lives_in: Berlin", "predicate": "lives_in",
               "object": "Berlin", "status": "active", "confidence": 0.86,
               "memory_type": "fact", "scope": "personal",
               "is_current": true, "degree": 3 } ],
  "edges": [ { "id": "e_1", "source": "665f...", "target": "665e...",
               "type": "supersedes", "label": "supersedes", "weight": 0.91 } ],
  "stats": { "nodes": 42, "edges": 57, "clusters": 6, "supersession_chains": 3 },
  "truncated": false
}
```

Node `id` is the memory id, so React Flow can render directly. Layout is computed client-side (`graphLayout.ts`); the server returns `degree` and `cluster_id` as layout hints.

### 3.11 `GET /stats`

```json
{
  "totals": { "memories": 143, "active": 121, "superseded": 12, "rejected": 6, "pending_review": 4 },
  "actions": { "REPLACE": 12, "MODIFY": 5, "COEXIST": 8, "REJECT": 6 },
  "conflict_rate": 0.18,
  "avg_confidence": 0.81,
  "series": {
    "memories_per_day": [ { "date": "2025-10-01", "created": 4, "superseded": 1 } ],
    "confidence_buckets": [ { "bucket": "0.9–1.0", "count": 41 } ]
  },
  "recent_activity": [ { "at": "...", "event": "action_applied", "summary": "..." } ]
}
```

### 3.12 `POST /ask` (stretch)

```json
{ "question": "Do I still work at Acme?", "as_of": null, "session_id": "s_8f2a" }
```

Returns `answer`, `citations[]`, `used_memory_ids[]`, `confidence`, `took_ms`. Refuses to answer when no memory clears `min_score` ("no stored memory supports an answer") — the anti-hallucination path.

---

## 4. Validation and limits

- `text` ≤ 8 000 chars per ingest call; `batch` ≤ 20 turns.
- `k` ≤ 25; `depth` ≤ 3; `max_nodes` ≤ 500.
- `as_of` must be a full ISO timestamp; future dates allowed (returns current state).
- Image/binary uploads not supported.
- Every mutating endpoint writes exactly one `audit_log` entry.
- Ingest is idempotent per `(session_id, message_id, text_hash)` — repeat calls return the stored outcome instead of duplicating memories.

## 5. OpenAPI

FastAPI generates `/docs` (Swagger) and `/openapi.json` automatically. Response models are the Pydantic schemas, so the generated spec is the source of truth; `frontend/src/lib/types` mirrors it by hand until a generator is worth adding.
