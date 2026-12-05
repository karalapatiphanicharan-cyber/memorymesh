# MemoryMesh Backend — Phase 8

FastAPI + MongoDB service for a conflict-aware long-term memory system. It owns
memories, immutable version history, explicit relationships, conflict records,
an append-only audit trail, the graph projection, dashboard analytics,
AI-assisted fact extraction, deterministic conflict resolution with temporal
reasoning and human confirmation, fully local semantic retrieval with
evidence-backed answers, and multi-turn conversations whose memory changes are
explicitly reviewed proposals.

- API base: `http://localhost:8000/api`
- Swagger: `http://localhost:8000/docs`
- Frontend: `frontend/` (React + Vite), configured with `VITE_API_BASE_URL`
- API reference: [`../docs/api-documentation.md`](../docs/api-documentation.md)

## Stack

| Concern | Choice |
| --- | --- |
| Runtime | Python 3.11+ (verified on 3.13) |
| Web | FastAPI + Uvicorn |
| Validation | Pydantic v2 + pydantic-settings |
| Database | MongoDB Atlas via **synchronous** PyMongo |
| Extraction | Ollama local instruct model (optional) + deterministic rule fallback |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2`, CPU, local only |
| Similarity | NumPy cosine similarity over a bounded in-memory index |
| Graph | NetworkX semantic suggestions layered over stored Phase 5 relations |
| Tests | Pytest + HTTPX TestClient + mongomock (isolated, never touches Atlas) |

Conflict decisions remain deterministic and explainable. The embedding/retrieval
layer improves recall; it never decides that two facts contradict each other.

## Project layout

```
backend/
├─ app/
│  ├─ main.py                 app factory, CORS, logging, error handlers
│  ├─ config.py               environment settings (no credential defaults)
│  ├─ database/
│  │  ├─ connection.py        PyMongo client lifecycle, ping, 503 behaviour
│  │  ├─ collections.py       the seven collection names
│  │  ├─ indexes.py           idempotent index creation
│  │  ├─ seed.py              CLI seeding from seed_data.json
│  │  └─ seed_data.json       Phase 2 demo dataset (29 memories, 20 relations…)
│  ├─ models/                 status/type enums and document vocabulary
│  ├─ schemas/                Pydantic request/response models
│  ├─ extraction/             extractor, Ollama client, rules, prompt,
│  │                          normalizer, validator, categorizer, dates,
│  │                          confidence
│  ├─ reasoning/              matcher, similarity rules, conflict detector,
│  │                          temporal reasoner, decision engine, resolution
│  │                          engine, explanations, ambiguity handler
│  ├─ embeddings/             model loader, text builder, embedding service,
│  │                          cosine similarity, index manager
│  ├─ retrieval/              query parser, semantic search, temporal filter,
│  │                          reranker, context builder, answer service
│  ├─ conversations/          repository, messages, bounded context, CRUD
│  ├─ chat/                   intent, retrieval context, citations, proposals,
│  │                          response generation, turn orchestration
│  ├─ graph/                  NetworkX builder + related-memory service
│  ├─ services/               memory, history, relation, conflict, event,
│  │                          graph, analytics, extraction, candidate, reasoning,
│  │                          embedding sync, retrieval
│  ├─ api/
│  │  ├─ dependencies.py      database + service graph per request
│  │  └─ routes/              health, memories, relations, conflicts, events,
│  │                          graph, analytics, extraction, candidates, reasoning,
│  │                          embeddings, retrieval, conversations, chat
│  └─ utils/                  errors, IDs, serialisation, pagination
├─ tests/                     API + service tests
├─ requirements.txt
├─ .env.example
└─ README.md
```

Routes contain no database queries and services never import FastAPI.

## Setup

```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Fill in `MONGODB_URI` with your Atlas connection string:

```
MONGODB_URI=mongodb+srv://<user>:<password>@<cluster>/...
DATABASE_NAME=memorymesh
FRONTEND_URL=http://localhost:5173
ENVIRONMENT=development
```

No credential is hardcoded and the URI is never sent to the browser.

Run:

```bash
uvicorn app.main:app --reload --port 8000
```

Startup connects to Atlas, creates the eight collections and their indexes. If the
database is unreachable the API still starts; `/api/health` reports
`degraded` and data routes answer `503`, so the failure is diagnosable.

### Seed the demo workspace

The Phase 2 dataset is reused so the dashboard, explorer, graph, timeline and
conflict queue all agree on first run.

```bash
python -m app.database.seed          # only when the database is empty
python -m app.database.seed --force  # replace the seven project collections
```

Seeding never runs automatically at startup.

### Embeddings and retrieval

The first embedding request downloads `all-MiniLM-L6-v2` (~90 MB) into
`~/.cache/huggingface` and loads it once per process. Existing data needs a
backfill; new, edited and approved memories synchronize automatically.

```bash
curl -X POST http://localhost:8000/api/embeddings/backfill -H "Content-Type: application/json" -d '{"limit": 500}'
curl http://localhost:8000/api/embeddings/status
curl -X POST http://localhost:8000/api/retrieval/search -H "Content-Type: application/json" -d '{"query":"Where am I studying?","top_k":3}'
```

If the model cannot load, the API stays up and retrieval returns `503
EMBEDDING_UNAVAILABLE`; every non-retrieval endpoint keeps working.

## Tests

```bash
python -m pytest -q
```

273 tests cover liveness/readiness, security headers, request IDs, body limits, rate limits, production configuration, health and DB separation, CRUD, history, search/filter/pagination,
validation, soft delete, relations, conflicts and resolution semantics, events,
graph shape/filters, analytics (including an empty database), service logic,
Phase 4 extraction, Phase 5 reasoning, and Phase 6 embeddings (text construction,
normalization, idempotence, dimensions, model failure, backfill/status), cosine
edge cases, retrieval (different wording, Top-K, threshold, category/status
filters, archived exclusion, missing embeddings), temporal modes, ambiguity,
answer grounding/fallback/refusal, graph semantic suggestions, all Phase 6
endpoints, and Phase 7 conversation CRUD/ordering/pagination, deletion without
memory loss, intent rules, multi-turn reference resolution, cited answers,
refusal, proposal creation/editing/approval/rejection, duplicates, conflict-aware
REPLACE, confirmed deletion/archive, citations and duplicate client requests. Every test uses `mongomock` through `tests/conftest.py`;
`tests/conftest.py` disables embedding synchronization and `tests/fakes.py`
provides deterministic embedding/model/LLM doubles, so no test downloads the
real model and production Atlas data is never touched.

## API summary

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | app status + database connectivity (separate fields) |
| POST | `/api/memories` | create memory + history + CREATED event |
| GET | `/api/memories` | filter, search, sort, paginate |
| GET | `/api/memories/stats` | counts by status |
| GET | `/api/memories/{id}` | one memory |
| PUT | `/api/memories/{id}` | partial update + snapshot + event |
| DELETE | `/api/memories/{id}` | soft delete (archive) |
| GET | `/api/memories/{id}/history` | immutable version snapshots |
| GET | `/api/memories/{id}/events` | audit trail for one memory |
| POST/GET | `/api/relations` | explicit relationships |
| GET/DELETE | `/api/relations/{id}` | one relationship |
| POST | `/api/conflicts` | record a supplied conflict |
| GET | `/api/conflicts` | filter by status/type/date |
| GET | `/api/conflicts/stats` | queue counts |
| GET | `/api/conflicts/{id}` | one conflict |
| PATCH | `/api/conflicts/{id}` | resolve / dispute / reject |
| GET | `/api/events` | audit trail, filtered and paginated |
| GET | `/api/events/{id}` | one event (read-only) |
| GET | `/api/graph` | React Flow nodes + edges, optional filters |
| GET | `/api/analytics/dashboard` | live counters, distributions, 7-day activity |
| POST | `/api/extraction/extract` | extract candidates without saving |
| POST | `/api/extraction/preview` | preview candidates without saving |
| POST | `/api/extraction/process` | extract and store `pending_review` candidates |
| GET | `/api/extraction/status` | Ollama/model availability and fallback |
| GET | `/api/candidates` | review queue, filter by status/category |
| GET | `/api/candidates/{id}` | one candidate |
| POST | `/api/candidates/{id}/approve` | create a memory from a candidate |
| POST | `/api/candidates/{id}/reject` | reject and keep for audit |
| POST | `/api/reasoning/analyze/{id}` | match a candidate without writing memories |
| GET | `/api/reasoning/{id}` | stored decision analysis |
| GET | `/api/reasoning/review` | cases requiring manual review |
| POST | `/api/reasoning/resolve/{id}` | execute an eligible decision |
| POST | `/api/reasoning/{id}/confirm` | confirm a proposed/changed decision |
| POST | `/api/reasoning/{id}/clarify` | record clarification and re-analyse |
| POST | `/api/embeddings/generate/{id}` | generate/refresh one embedding |
| POST | `/api/embeddings/backfill` | embed stored memories in a bounded batch |
| GET | `/api/embeddings/status` | coverage, staleness and model metadata |
| POST | `/api/retrieval/search` | semantic search with temporal/status filters |
| POST | `/api/retrieval/answer` | evidence-backed answer with source memory IDs |
| GET | `/api/memories/{id}/related` | stored + suggested related memories |
| GET | `/health` | process liveness (no database call) |
| GET | `/ready` | readiness; pings MongoDB and returns 503 when unavailable |
| GET | `/api/system/status` | active mode, safe capabilities, embedding/LLM availability |
| POST/GET | `/api/conversations` | create / list conversations |
| GET/PATCH/DELETE | `/api/conversations/{id}` | read / rename or archive / delete conversation |
| GET | `/api/conversations/{id}/messages` | paginated chronological history |
| GET | `/api/conversations/{id}/proposals` | proposals raised in a conversation |
| POST | `/api/chat/{id}/message` | one conversational turn |
| GET | `/api/chat/{id}/history` | history with citations and live proposals |
| GET/PATCH | `/api/chat/proposals/{id}` | read / edit and re-analyse a proposal |
| POST | `/api/chat/proposals/{id}/approve` | apply the Phase 5 decision |
| POST | `/api/chat/proposals/{id}/reject` | reject without writing |

## Data design

Collections: `memories`, `memory_history`, `memory_relations`,
`memory_conflicts`, `memory_events`, `memory_sources`, `memory_candidates`,
`memory_embeddings`, plus Phase 7 `conversations`, `conversation_messages` and
`memory_proposals`.

Phase 4 migration: the memory category enum now includes `Interests`,
`Technology` and `Other`, and `memory_candidates` stores extracted facts.

Phase 5 migration: `memory_candidates` stores decision/review/resolution fields
and match snapshots; `memory_conflicts` stores decision metadata. All are
optional/defaulted, so older documents remain readable. Indexes are created
idempotently at startup.

Phase 6 migration: the new `memory_embeddings` collection stores one embedding
record per memory (vector, model name, actual dimension, content hash, text
version, timestamps) with a unique `memory_id` index. Memory documents are
unchanged. Archived memories keep their embedding for history but are excluded
from retrieval.

Phase 7 migration: `conversations` stores chat metadata, `conversation_messages`
stores ordered turns (`sequence`, citations, proposal references,
`client_message_id`) and `memory_proposals` wraps a Phase 4 candidate and its
Phase 5 analysis. No memory document is copied into chat storage, and deleting a
conversation never deletes a memory.

Phase 8 adds no collections. It adds compound indexes for status/category,
status/updated, event type/time, conversation status/last-message and proposal
status/time, with the same idempotent startup routine. Startup never seeds or
deletes data.

Operational controls: validated production configuration, PyMongo pool bounds,
request IDs, security headers, request-size limits, in-process rate limits,
JSON logs in production, graceful shutdown, `/health`, `/ready` and
`/api/system/status`. CORS uses `CORS_ORIGINS` and rejects wildcards in
production. See `docs/environment-setup.md` and `docs/deployment-guide.md`.

- Public IDs are prefixed strings (`mem_…`, `rel_…`, `cf_…`, `evt_…`, `hist_…`,
  `src_…`); MongoDB `_id` never leaves the service layer.
- All timestamps are UTC and returned as ISO-8601.
- Create/edit/archive/resolve write a history snapshot and an audit event.
- `DELETE /memories/{id}` archives: status `archived`, `valid_to` closed, record
  and relationships retained for audit.
- Manual conflict review applies REPLACE / MODIFY / COEXIST / REJECT to two
  memories; `dispute` keeps the conflict open. Closed conflicts are terminal.
- Phase 5 reasoning analyzes a candidate first, then resolves it: REPLACE closes
  the old interval and adds `SUPERSEDES`; MODIFY updates in place; COEXIST adds a
  new memory and `RELATED_TO`; REJECT creates no memory. All paths retain history,
  source provenance and audit events.
- Events are append-only: there are no update or delete endpoints.

**Deviation from [`docs/03-data-model.md`](../docs/03-data-model.md):** the Phase 3
brief fixes different collection and field names (`memory_history`,
`memory_conflicts`, `memory_events`, `memory_sources`, `attribute`/`value`,
`source` as a label). This implementation follows the Phase 3 brief so the
frontend contract and the collection schema agree. Embeddings, dedupe keys and
version counters remain deferred; the current demo is single-workspace.

## Errors

All failures use one envelope and never expose stack traces or database
internals:

```json
{ "error": { "code": "MEMORY_NOT_FOUND", "message": "Memory 'mem_x' was not found", "details": null } }
```

`400` invalid operation, `404` missing resource, `409` duplicate/terminal state,
`422` schema validation, `503` database unavailable, `500` unexpected error
(logged server-side).

## Security notes

- Credentials live only in `backend/.env` (gitignored); `.env.example` is empty.
- CORS allows the configured `FRONTEND_URL` plus loopback origins in development;
  production never uses a wildcard.
- Pagination is bounded by `MAX_PAGE_SIZE` (default 100).
- Request bodies reject extra fields; path IDs are validated by lookup and return
  404, never a raw Mongo error.
- No authentication yet; every request uses the single demo workspace.
- Extraction uses Ollama only when a model is installed. The rule fallback is
  intentionally narrow and reports itself in `extraction_method`/`warnings`.
- Embeddings are local and NumPy-based (bounded 5,000 records, 30 s index
  cache); there is no external vector database. Similarity is relevance only and
  never creates contradictions or supersessions.
- The first run needs network access to download the model; if it is unavailable,
  retrieval reports `503 EMBEDDING_UNAVAILABLE` and the rest of the app works.
- Reranking is a transparent weighted score, not a learned or calibrated model.
- Contradictions without explicit change language remain review cases, and a
  change without a date closes the old interval at receipt time.
- Chat intents are deterministic rules; the local model may only disambiguate an
  UNKNOWN turn and can never select DELETE. Reference resolution is heuristic.
- Proposal approval is the only chat write path and reuses Phase 5; editing a
  proposal re-runs the analysis. Duplicate proposals cannot be approved.
- Chat deletion requires a decisive semantic match and archives rather than
  hard-deleting. Conversations have no per-user isolation (no auth yet).

## Known limitations

- MongoDB Atlas credentials are required for runtime; CI/tests use mongomock.
- No authentication or per-user scoping yet.
- Analytics 7-day activity is computed in Python from stored events (fine at demo
  scale, would become an aggregation pipeline at larger volume).
- Candidate editing is done through the analyze/approval payload; there is no
  separate PATCH endpoint yet.
- Synchronous PyMongo is intentional (Phase 3 brief); move to Motor if concurrency
  demands it.
- Resolved reasoning cases and closed conflicts cannot be re-opened.
- REPLACE operates on the primary matched memory; multiple matches force review.
- Transactions require a replica set. Standalone MongoDB uses compensating
  rollback, which is tested but is not a substitute for a transaction.
