# 03 — Data Model (MongoDB)

Database: `memorymesh`. Eight collections. Embeddings live inline on the memory document (one document = one atomic memory), everything else is a link.

Naming: snake_case in documents, camelCase in the API (Pydantic aliases), UTC datetimes.

---

## 1. `memories` — the canonical store

One document per atomic assertion. Never hard-overwritten by the pipeline; state transitions bump `version` and write `memory_versions`.

```jsonc
{
  "_id": ObjectId("..."),
  "user_id": "demo-user",

  // canonical assertion
  "content": "User lives in Berlin",          // human-readable, regenerated on change
  "subject": "user",                          // canonical entity key
  "predicate": "lives_in",                    // canonical, from predicate registry
  "predicate_raw": "am living in",
  "object": "Berlin",                         // canonical value
  "object_raw": "Berlin, Germany",
  "object_normalized": "berlin",              // lowercase, trimmed, unit-normalized
  "memory_type": "fact",                      // fact|preference|goal|relationship|event|opinion|skill|constraint

  // scoping
  "scope": { "type": "personal", "ref": null },  // personal|work|health|project|other ; ref = project id/name

  // semantics
  "entities": [{ "text": "Berlin", "type": "location", "canonical": "berlin" }],
  "qualifiers": {
    "polarity": "affirmed",                   // affirmed|negated
    "modality": "asserted",                   // asserted|hedged|hypothetical
    "time_expression": null                   // "since 2024", "last year", "used to"
  },

  // trust
  "confidence": 0.86,                         // 0..1, see §8
  "importance": 0.5,                          // 0..1, user-pinned or type default

  // lifecycle
  "status": "active",                         // active|superseded|historical|rejected|pending
  "valid_from": "2025-09-01T00:00:00Z",       // world validity start (null = unknown)
  "valid_to": null,                           // null = still valid
  "date_granularity": "day",                  // instant|day|month|year
  "is_current": true,                         // invariant: status=="active"
  "version": 1,

  // provenance
  "source": {
    "type": "conversation",                   // conversation|manual|document|import
    "session_id": "s_8f2a...",
    "message_id": "m_3c1b...",
    "raw_text": "I moved to Berlin last month.",
    "span": { "start": 0, "end": 32 },
    "speaker": "user",
    "extractor_version": "extract-v1",
    "model": "extraction-model-id",
    "ingested_at": "2025-10-04T09:12:00Z"
  },

  // retrieval
  "embedding": [0.0134, -0.0921, ...],        // 384 floats, all-MiniLM-L6-v2
  "embedding_model": "all-MiniLM-L6-v2",
  "embedded_at": "2025-10-04T09:12:01Z",

  // links
  "supersedes": ["<memory_id_1>"],
  "superseded_by": "<memory_id_2>",           // null when current
  "conflict_ids": ["<conflict_id>"],

  // dedupe
  "dedupe_key": "sha1(user|subject|predicate|personal|berlin)",

  "created_at": "2025-10-04T09:12:01Z",
  "updated_at": "2025-10-04T09:12:01Z",
  "archived_at": null,
  "tags": ["relocation"]
}
```

### Invariants (enforced in `services/memory/lifecycle.py`)

1. `is_current == (status == "active")`.
2. `valid_to == null` for `active`; non-null for `superseded` and `historical`.
3. `active` memories have a `superseded_by` of `null`; `superseded` memories have a non-null one.
4. `(user_id, dedupe_key)` is unique among active memories.
5. `version` increments monotonically; every increment produces one `memory_versions` row.
6. `embedding` length is exactly 384; `embedding_model` matches the configured model.
7. `rejected` memories are retained for audit but excluded from retrieval and graph rendering.

## 2. `memory_versions` — immutable snapshots

```jsonc
{
  "_id": ObjectId("..."),
  "memory_id": "<memory_id>",
  "user_id": "demo-user",
  "version": 2,
  "snapshot": { /* full memory doc without embedding, minus _id */ },
  "change": {
    "action": "MODIFY",                       // CREATED|MODIFY|REPLACE_OUT|REPLACE_IN|COEXIST|REJECT|ARCHIVE
    "changed_fields": ["object", "content"],
    "previous_values": { "object": "Bangalore", "content": "User lives in Bangalore" },
    "reason": "User corrected their city of residence.",
    "conflict_id": "<conflict_id>",
    "actor": "system"                          // system|user
  },
  "created_at": "2025-11-02T11:00:00Z"
}
```

No index on `embedding` here (space); snapshots are for display/export, not search.

## 3. `conflicts` — the decision record (product differentiator)

```jsonc
{
  "_id": ObjectId("..."),
  "user_id": "demo-user",
  "incoming_memory_id": "<new memory>",
  "existing_memory_ids": ["<old memory>"],
  "relation": "contradiction",                // contradiction|refinement|duplicate|negation|supersede|unrelated
  "action": "REPLACE",                        // REPLACE|MODIFY|COEXIST|REJECT
  "status": "auto_resolved",                  // auto_resolved|pending_review|overridden|dismissed
  "confidence": 0.91,
  "evidence": {
    "detector": "hybrid",                     // rule|llm|hybrid
    "rule_score": 0.95,
    "llm_score": 0.88,
    "features": {
      "similarity": 0.83,
      "scope_match": true,
      "predicate_functional": true,
      "polarity_flip": false,
      "newer_assertion": true,
      "hedged": false,
      "explicit_correction": true
    }
  },
  "rationale": "Both memories assert a functional predicate in the personal scope; the newer statement explicitly corrects the previous value.",
  "candidate": { /* snapshot of incoming assertion */ },
  "existing": [{ /* snapshot of conflicting assertions */ }],
  "resolved_by": "system",
  "resolved_at": "2025-11-02T11:00:00Z",
  "created_at": "2025-11-02T11:00:00Z"
}
```

Snapshots are embedded so the review UI stays stable even if the underlying memory changes later.

## 4. `memory_relations` — graph edges (source of truth)

```jsonc
{
  "_id": ObjectId("..."),
  "user_id": "demo-user",
  "from_id": "<memory_id>",
  "to_id": "<memory_id>",
  "type": "supersedes",                       // supersedes|conflicts_with|coexists_with|same_topic|derived_from
  "weight": 0.91,
  "directed": true,
  "conflict_id": "<conflict_id>|null",
  "created_at": "2025-11-02T11:00:00Z"
}
```

Unique index on `(user_id, from_id, to_id, type)`. `conflicts_with` stored once with `directed: false`. Supersession is materialized as both `supersedes` (from new → old) and the memory's `superseded_by` backlink.

## 5. `sessions` and `messages`

```jsonc
// sessions
{ "_id": ObjectId, "user_id": "demo-user", "title": "Relocation chat",
  "started_at": "...", "ended_at": null, "message_count": 7,
  "metadata": { "channel": "web" } }

// messages
{ "_id": ObjectId, "session_id": "<id>", "user_id": "demo-user",
  "role": "user",                            // user|assistant|system
  "content": "I moved to Berlin last month.",
  "turn_index": 3, "created_at": "...", "extracted": true }
```

## 6. `audit_log` — append-only

```jsonc
{
  "_id": ObjectId("..."),
  "user_id": "demo-user",
  "entity_type": "memory",                   // memory|conflict|relation|session
  "entity_id": "<id>",
  "event": "action_applied",                 // created|extracted|embedded|conflict_detected|
                                             // action_applied|overridden|archived|restored|search
  "action": "REPLACE",
  "summary": "lives_in: Bangalore → Berlin",
  "payload": { "before": {...}, "after": {...} },
  "actor": "system",
  "request_id": "req_...",
  "created_at": "..."
}
```

Writes are inserts only; no update/delete endpoints exist for this collection.

## 7. `users`

```jsonc
{ "_id": ObjectId, "user_id": "demo-user", "display_name": "Demo User",
  "timezone": "Europe/Berlin", "created_at": "...", "settings": { "auto_apply_threshold": 0.75 } }
```

## 8. Confidence model

```
confidence = clamp(
    0.50 * extraction_confidence
  + 0.20 * source_reliability        // conversation 0.7, manual 0.9, document 0.8, import 0.6
  + 0.20 * corroboration             // 0.5 base; +0.25 per independent corroborating source, cap 1.0
  + 0.10 * user_confirmation         // 1.0 if user confirmed/edited, else 0
, 0, 1)
```

Stored, not recomputed on read. Recomputed only when corroboration or user action changes. `importance` defaults by type: goals 0.8, constraints 0.8, relationships 0.7, facts 0.5, preferences 0.4, opinions 0.3.

## 9. Indexes

```js
// memories
db.memories.createIndex({ user_id: 1, status: 1, updated_at: -1 })
db.memories.createIndex({ user_id: 1, subject: 1, predicate: 1, "scope.type": 1, "scope.ref": 1 })
db.memories.createIndex({ user_id: 1, "scope.type": 1, is_current: 1 })
db.memories.createIndex({ user_id: 1, created_at: -1 })
db.memories.createIndex({ user_id: 1, superseded_by: 1 })
db.memories.createIndex(
  { user_id: 1, dedupe_key: 1 },
  { unique: true, partialFilterExpression: { status: "active" } }
)

// versions / relations / conflicts / audit
db.memory_versions.createIndex({ memory_id: 1, version: 1 }, { unique: true })
db.memory_versions.createIndex({ user_id: 1, created_at: -1 })
db.memory_relations.createIndex({ user_id: 1, from_id: 1, to_id: 1, type: 1 }, { unique: true })
db.memory_relations.createIndex({ user_id: 1, type: 1 })
db.conflicts.createIndex({ user_id: 1, status: 1, created_at: -1 })
db.conflicts.createIndex({ user_id: 1, existing_memory_ids: 1 })
db.audit_log.createIndex({ user_id: 1, created_at: -1 })
db.audit_log.createIndex({ entity_type: 1, entity_id: 1, created_at: 1 })
db.messages.createIndex({ session_id: 1, turn_index: 1 })
```

### Atlas Vector Search index (`vector_index`)

```json
{
  "fields": [
    { "type": "vector", "path": "embedding", "numDimensions": 384, "similarity": "cosine" },
    { "type": "filter", "path": "user_id" },
    { "type": "filter", "path": "status" },
    { "type": "filter", "path": "memory_type" },
    { "type": "filter", "path": "scope.type" },
    { "type": "filter", "path": "is_current" }
  ]
}
```

Fallback when Vector Search is unavailable (local MongoDB, or M0 limitation): `embeddings/vector_store.py` computes cosine over a user-filtered candidate set — acceptable for < 5 000 memories in a demo, documented and hidden behind the same `VectorSearch` protocol.

## 10. Size and retention notes

- 384 floats ≈ 1.5 KB BSON per memory; 10 000 memories ≈ 30 MB. Well inside M0.
- `audit_log` and `memory_versions` grow monotonically; no TTL for the hackathon demo (they are the feature). Cap graph payloads instead.
- Rejected memories are retained but excluded from retrieval, graph and stats-by-default (counted separately).
