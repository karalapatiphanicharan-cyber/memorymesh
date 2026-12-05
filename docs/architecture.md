# MemoryMesh Architecture

## 1. System context

```mermaid
flowchart LR
  U[User browser] -->|HTTPS| F[React SPA]
  F -->|JSON /api| A[FastAPI API]
  A -->|PyMongo pool| M[(MongoDB)]
  A -->|lazy load + cache| E[Sentence Transformer\nall-MiniLM-L6-v2]
  A -. optional HTTP .-> O[Ollama]
  A -->|safe status| F
```

The frontend is a static SPA. The API is the only component with database
access. MongoDB credentials never reach the browser. The embedding model and
Ollama are server-side and optional.

## 2. Backend layers

| Layer | Modules | Responsibility |
| --- | --- | --- |
| Transport | `api/routes/*`, middleware | Validation, status codes, errors, rate limits, security headers, request IDs |
| Orchestration | `services/*`, `chat/*`, `conversations/*` | Use cases, turn pipeline, proposal lifecycle |
| Domain | `extraction/*`, `reasoning/*`, `retrieval/*`, `embeddings/*` | Deterministic rules, matching, decisions, retrieval |
| Persistence | `database/*` | Connection pooling, collection constants, idempotent indexes |
| Cross-cutting | `config.py`, `logging_config.py`, `utils/*` | Validated settings, JSON logs, serialization, pagination |

Dependencies are assembled per request in `api/dependencies.py`; the embedding
model and extraction engine are process-wide singletons.

## 3. Frontend layers

- `app/` — router, providers, lazy route boundaries, error boundary.
- `pages/` — seven workspace routes plus a 404.
- `components/` — layout, chat, memories, conflicts, graph, timeline, settings,
  shared controls.
- `hooks/` — workspace cache, memories, chat session, graph, timeline, conflicts,
  extraction, semantic search, system status.
- `services/` — one transport module (`api.ts`) with timeout and consistent
  errors; feature services map API payloads to UI types.
- `services/store.ts` — a small external store for the shared workspace snapshot.

## 4. Data model

Eleven collections:

| Collection | Purpose | Key indexes |
| --- | --- | --- |
| `memories` | Current, historical, disputed, archived assertions | unique `memory_id`; status/category; status+updated |
| `memory_history` | Immutable snapshots | unique `history_id`; memory+changed_at |
| `memory_relations` | Typed, directional edges | unique relation and pair+type |
| `memory_conflicts` | Contradictions and review state | unique `conflict_id`; status+created |
| `memory_events` | Append-only audit trail | unique `event_id`; memory+time; type+time |
| `memory_sources` | Provenance per memory | unique `source_id`; source type |
| `memory_candidates` | Extracted facts awaiting review | unique `candidate_id`; status, review status |
| `memory_embeddings` | One vector per memory + content hash | unique `memory_id`; model+dimension |
| `conversations` | Chat metadata, status, message count | unique id; status+last_message |
| `conversation_messages` | Ordered turns, citations, proposal refs | unique id; conversation+sequence |
| `memory_proposals` | Reviewed chat memory changes | unique id; conversation, status |

MongoDB's internal `_id` never leaves the service layer. Public IDs use typed
prefixes (`mem_`, `msg_`, `conv_`, `prop_`, …).

## 5. Request paths

### Read

```
GET /api/memories → pagination validation → MemoryService → Mongo
                  → strip _id → Pydantic response
```

### Chat turn

```
message → conversation check → persist user turn → bounded context
        → intent classification → retrieval / extraction / deletion lookup
        → answer or proposal → persist assistant turn → response
```

### Write proposal

```
extraction candidate → Phase 5 analysis (read-only) → proposal row
approve → resolve(confirmed) → new/modified memory + history + event + embedding
```

## 6. Reliability and degraded mode

| Dependency | Failure behavior |
| --- | --- |
| MongoDB | `/health` 200, `/ready` 503, data routes 503, UI offline banner |
| Embedding model | semantic endpoints 503, exact search and CRUD continue, UI degraded banner |
| Ollama | rule extraction and retrieval answers continue, LLM marked unavailable |
| Provider timeout | bounded HTTP timeouts, fallback or safe error — never a hung request |

`/api/system/status` is the single source of truth for the active mode. It never
loads the embedding model; it reports whether it is configured, ready or failed.

## 7. Security boundaries

- Strict CORS allow-list; production wildcards rejected at startup.
- Request bodies limited by `MAX_REQUEST_BYTES` plus per-schema bounds.
- In-process sliding-window limits on expensive routes.
- Standard security headers and no-store caching on API responses.
- Error envelopes contain codes and safe messages, never stack traces.
- Logs exclude bodies, headers, query strings and credentials; MongoDB errors log
  only the exception class.
- Configuration validation fails production startup when required values are
  missing.
- No LLM output is executed as code or used to build database queries.

## 8. Deployment topology

```mermaid
flowchart TB
  B[Browser] --> V[Vercel static SPA]
  V -->|VITE_API_BASE_URL| R[Render Docker web service\nFastAPI + CPU embeddings]
  R --> A[(MongoDB Atlas)]
  R -. optional, usually local only .-> O[Ollama]
```

Docker Compose mirrors this locally with MongoDB, API and nginx. See
[`deployment-guide.md`](deployment-guide.md).

## 9. Scaling notes

The current design targets a demo-scale single workspace. Known scaling seams:

- `EmbeddingIndexManager` can be replaced by a vector database.
- Rate limiting needs a shared store across workers.
- Workspace loading fetches bounded pages; large datasets need server-side
  virtualized lists or cursor pagination.
- Embedding backfills are synchronous; a job queue would be appropriate for large
  collections.
- Graph projection is computed per request; caching would help large graphs.
