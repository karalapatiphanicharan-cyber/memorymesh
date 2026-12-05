# MemoryMesh

**A conflict-aware long-term memory system for AI assistants.**

MemoryMesh gives an AI assistant durable, structured memory without silently
overwriting the past. Facts are extracted, matched against what is already
stored, checked for contradictions, resolved with an explicit decision, and kept
with history, provenance and audit events. Retrieval is local and evidence-based:
answers cite real memories, and chat can propose changes but never saves one
without approval.

> **Status:** Phase 8 complete — production hardening, browser-tested workflows,
> Docker/Render/Vercel configuration and documentation. No public deployment was
> performed from this workspace.

---

## 1. Problem statement

Most "AI memory" features append text and retrieve it by semantic similarity.
That approach fails when a user changes their mind:

> "I moved to Berlin."

A naive system now remembers both Bangalore and Berlin and confidently returns
either one. MemoryMesh models memory as **versioned, auditable state**:

| Decision | Meaning | Example |
| --- | --- | --- |
| **REPLACE** | New fact supersedes the old one; the old record becomes historical. | `Location: Bangalore → Berlin` |
| **MODIFY** | Same fact with a corrected detail; amended with a history snapshot. | Birthday day corrected |
| **COEXIST** | Both facts are valid in different scopes. | Works in Berlin, lives in Potsdam |
| **REJECT** | Incoming claim is not trustworthy enough to change memory. | Unsupported contradiction |

The assistant distinguishes **conversation context** from **long-term memory**.
A chat message is never automatically permanent: it becomes a reviewed proposal.

## 2. Key features

- **Structured memory CRUD** with categories, confidence, source, validity
  windows, soft archive and immutable history.
- **AI-assisted extraction** through a local Ollama model when available, with a
  deterministic rule fallback. Every fact is grounded in the source text.
- **Conflict detection and temporal reasoning**: duplicate, contradiction,
  refinement, context difference, temporal difference and supersession, resolved
  by deterministic rules and human confirmation.
- **Local semantic retrieval** with `all-MiniLM-L6-v2`, 384-dimensional vectors,
  status/category/temporal filters, transparent reranking and citations.
- **Evidence-backed answers** that refuse when no stored memory passes the
  relevance threshold; no invented personal facts.
- **Multi-turn chat** with bounded context, anaphora resolution, deterministic
  intent routing and server-stored conversations.
- **Reviewed memory proposals** for additions, updates and deletion; approve,
  edit or reject. Deletion archives with history.
- **Interactive graph and timeline** built from stored records and relationships.
- **Operational readiness**: `/health`, `/ready`, `/api/system/status`, safe
  degraded-mode reporting, rate limits, security headers, request IDs, structured
  logs and validated configuration.

## 3. System architecture

```mermaid
flowchart LR
  U[Browser] --> F[React + Vite + TypeScript\nTailwind · React Flow · Recharts]
  F -->|JSON /api| A[FastAPI\nPydantic · PyMongo]
  A --> D[(MongoDB Atlas)]
  A --> E[Local embeddings\nall-MiniLM-L6-v2]
  A -. optional .-> O[Ollama\nlocal LLM]
  A --> S[System status\ncapabilities / degraded mode]
```

```mermaid
flowchart TD
  M[User message] --> C[Bounded conversation context]
  C --> I[Intent classifier]
  I -->|ASK| R[Semantic retrieval]
  R --> T[Temporal filter + rerank]
  T --> V[Evidence context]
  V --> G[Answer generation or refusal]
  G --> CIT[Citations from real memory IDs]
  I -->|ADD / UPDATE| X[Phase 4 extraction]
  X --> M2[Phase 5 conflict analysis]
  M2 --> P[Memory proposal]
  P -->|approve| RES[Phase 5 resolution\nhistory + audit + embeddings]
  P -->|reject| N[Nothing written]
  I -->|DELETE| ID[Exact semantic identification]
  ID --> P
```

**Operating modes**

- **Full AI** — database, embeddings and the local LLM are available.
- **Degraded** — core memory CRUD, exact search, graph, timeline and rule-based
  extraction work; semantic retrieval or the LLM is reported unavailable.
- **Offline** — database unavailable; liveness still answers, data routes return
  503, the UI shows an offline banner.

The UI reads the actual mode from `/api/system/status`; it does not assume full AI.

## 4. Technology stack

**Frontend** React 18 · Vite 6 · TypeScript · Tailwind CSS · React Flow
(`@xyflow/react`) · Recharts · React Router · Zod

**Backend** Python 3.13 · FastAPI · Pydantic v2 · Uvicorn · PyMongo

**Database** MongoDB (Atlas or local) · eleven collections · idempotent indexes

**AI / retrieval** Sentence Transformers `all-MiniLM-L6-v2` (local, CPU) ·
NumPy cosine similarity · NetworkX graph projection · Ollama (optional)

**Testing** Pytest · HTTPX · mongomock · Vitest · Testing Library · Playwright

No paid LLM API, no hosted embedding API and no authentication.

## 5. Project structure

```
MemoryMesh/
├─ backend/
│  ├─ app/
│  │  ├─ api/routes/          FastAPI routers (memories, chat, system, …)
│  │  ├─ chat/                intents, context, proposals, citations, answers
│  │  ├─ conversations/       conversation repository, messages, context
│  │  ├─ database/            connection pool, collections, indexes, seed
│  │  ├─ embeddings/          model cache, text builder, index manager
│  │  ├─ extraction/          Ollama client, rule fallback, validation
│  │  ├─ reasoning/           matching, conflicts, decisions, resolution
│  │  ├─ retrieval/           query parser, semantic search, rerank, answers
│  │  └─ main.py              app factory, middleware, lifecycle
│  ├─ tests/                  unit + API tests
│  ├─ Dockerfile
│  └─ .env.example
├─ frontend/
│  ├─ src/                    pages, components, hooks, services, types
│  ├─ e2e/                    Playwright workflows
│  ├─ Dockerfile · nginx.conf · vercel.json
│  └─ .env.example
├─ docs/                      architecture, API, deployment, testing, privacy, …
├─ docker-compose.yml
├─ render.yaml
└─ README.md
```

## 6. Installation

**Prerequisites:** Python 3.11+ (3.13 tested), Node 20+ (22 tested), MongoDB
(local or Atlas), ~500 MB disk for the optional embedding model.

```bash
git clone <your-repository-url> MemoryMesh
cd MemoryMesh

cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env       # Windows: copy .env.example .env
```

```bash
cd frontend
npm install
cp .env.example .env       # Windows: copy .env.example .env
```

## 7. Environment setup

Backend (`backend/.env`) — never commit it:

```ini
MONGODB_URI=mongodb://127.0.0.1:27017
DATABASE_NAME=memorymesh
ENVIRONMENT=development
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
LOG_LEVEL=INFO
DOCS_ENABLED=true

EMBEDDING_ENABLED=true
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DEVICE=cpu
EMBEDDING_BATCH_SIZE=32

EXTRACTION_PROVIDER=auto
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
EXTRACTION_FALLBACK_ENABLED=true

RETRIEVAL_TOP_K=5
RETRIEVAL_MIN_SIMILARITY=0.30
CHAT_CONTEXT_MESSAGES=6
CHAT_MAX_MESSAGE_CHARS=4000

RATE_LIMIT_ENABLED=true
RATE_LIMIT_REQUESTS=120
EXPENSIVE_RATE_LIMIT_REQUESTS=20
MAX_REQUEST_BYTES=1048576
```

Frontend (`frontend/.env`):

```ini
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_API_TIMEOUT_MS=60000
```

`ENVIRONMENT=production` requires `MONGODB_URI` and explicit CORS origins and
rejects wildcard CORS. See [`docs/environment-setup.md`](docs/environment-setup.md).

## 8. MongoDB configuration

1. Use a local server or an Atlas M0 cluster.
2. Create a least-privilege database user and set `MONGODB_URI`.
3. Restrict network access; allow only your API host.
4. Indexes are created idempotently at startup. Startup never deletes or seeds.
5. Seed the optional demo dataset manually:

```bash
cd backend
python -m app.database.seed          # only when the database is empty
python -m app.database.seed --force  # replaces project collections (destructive)
```

Backup/restore and Atlas details: [`docs/deployment-guide.md`](docs/deployment-guide.md).

## 9. Backend startup

```bash
cd backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Liveness: <http://127.0.0.1:8000/health>
- Readiness: <http://127.0.0.1:8000/ready>
- Safe status: <http://127.0.0.1:8000/api/system/status>
- Swagger: <http://127.0.0.1:8000/docs>
- Legacy health: <http://127.0.0.1:8000/api/health>

Generate embeddings for existing data:

```bash
curl -X POST http://127.0.0.1:8000/api/embeddings/backfill \
  -H "Content-Type: application/json" -d '{"limit":50}'
```

## 10. Frontend startup

```bash
cd frontend
npm run dev      # http://127.0.0.1:5173
npm run build    # production build in dist/
npm run preview  # serve the build on :4173
```

All routes are lazy-loaded. The initial production bundle is ~302 kB
(96.9 kB gzip); the graph and dashboard load their heavier chunks on demand.

## 11. AI model setup

- Embeddings run locally. The first semantic request downloads the MiniLM model
  once; it is cached by Sentence Transformers and the model is loaded once per
  process, never per request.
- `EMBEDDING_ENABLED=false` runs explicit degraded mode: memory management and
  exact search work; semantic calls return a clear `503 EMBEDDING_UNAVAILABLE`.
- After changing the model, re-run the backfill. A dimension mismatch is reported,
  never hidden.
- Backend tests disable embedding sync and never download the model.

## 12. Ollama configuration

Ollama is optional and only used for free-form extraction, intent disambiguation
and more natural evidence-grounded answers.

```bash
ollama pull llama3.2:3b
ollama serve
```

Set `OLLAMA_MODEL` to an installed model. When Ollama is unreachable:

- extraction uses the deterministic rule fallback (reported in API/UI),
- chat still answers from retrieved evidence,
- proposals and memory CRUD continue to work,
- `/api/system/status` reports the LLM unavailable and the UI shows degraded mode.

Ollama is generally not available on free managed Python hosts. Do not assume it
in production.

## 13. API documentation

Interactive docs are served at `/docs` (disable with `DOCS_ENABLED=false`).
The full reference is [`docs/api-documentation.md`](docs/api-documentation.md).

Core routes:

| Area | Routes |
| --- | --- |
| System | `GET /health`, `GET /ready`, `GET /api/system/status`, `GET /api/health` |
| Memories | `GET/POST /api/memories`, `GET/PUT/DELETE /api/memories/{id}`, stats, history, events, related |
| Conflicts | `GET /api/conflicts`, `PATCH /api/conflicts/{id}` |
| Extraction | `POST /api/extraction/extract`, `/preview`, `/process`, `GET /api/extraction/status` |
| Reasoning | analyze, review queue, resolve, confirm, clarify |
| Retrieval | `POST /api/retrieval/search`, `POST /api/retrieval/answer` |
| Embeddings | `POST /api/embeddings/backfill`, generate, status |
| Conversations | CRUD, messages, proposals |
| Chat | `POST /api/chat/{conversation_id}/message`, history, proposal approve/reject/edit |
| Graph / analytics | `/api/graph`, `/api/analytics/dashboard` |

Errors use a consistent envelope:

```json
{ "error": { "code": "VALIDATION_ERROR", "message": "…", "details": [] } }
```

Every response carries `X-Request-ID`, security headers and a response-time
header. Expensive routes are rate-limited.

## 14. Memory lifecycle

```mermaid
flowchart LR
  A[Raw text] --> B[Extraction\ncandidates]
  B --> C[Human review]
  C --> D[Phase 5 analysis]
  D --> E{Decision}
  E -->|REPLACE| F[Old → historical\nnew current]
  E -->|MODIFY| G[In-place amendment\nwith history]
  E -->|COEXIST| H[Both current\nRELATED_TO]
  E -->|REJECT| I[Nothing stored]
  F --> J[Audit + provenance + embedding]
  G --> J
  H --> J
```

Approval is the only write path from chat. Editing a proposal re-runs analysis.
Duplicate proposals cannot be approved. Rejected proposals remain for audit but
are never active memories.

## 15. Conflict resolution

Memory matching uses subject, canonical attribute, value, category, context and
temporal evidence. Category alone never creates a match. Conflict types include
duplicate, contradiction, refinement, multi-value addition, context difference,
temporal difference and explicit supersession.

Resolution preserves history:

- **REPLACE** closes the old validity interval and creates a `SUPERSEDES` edge.
- **MODIFY** updates in place and stores the previous version.
- **COEXIST** keeps both and links them with `RELATED_TO`.
- **REJECT** creates no memory.

MongoDB transactions are used where available; standalone MongoDB uses the
tested compensating rollback. Full design:
[`docs/conflict-resolution-architecture.md`](docs/conflict-resolution-architecture.md).

## 16. Semantic retrieval

```
query → local embedding → cosine similarity → category/status/temporal filter
      → transparent rerank → bounded context → evidence answer or refusal
```

- Vectors live in `memory_embeddings`, one record per memory, keyed by content
  hash so unchanged memories are not re-embedded.
- Archived and rejected records are excluded by default.
- MiniLM cosine scores are lower than hosted models; the calibrated default floor
  is `0.30`. Similarity is relevance, never proof of truth.
- Answers use only evidence that passed retrieval. Without evidence the exact
  refusal message is returned and no model is called.
- Citations include real memory IDs, category, validity and source text.

Details: [`docs/semantic-retrieval-architecture.md`](docs/semantic-retrieval-architecture.md).

## 17. Temporal reasoning

MemoryMesh separates **valid time** (when a fact was true) from **transaction
time** (when it was recorded). It resolves explicit dates, preserves uncertain
wording without inventing dates, and closes intervals only on explicit change
language. Retrieval supports `CURRENT`, `HISTORICAL`, `ALL` and conservative
`AUTO`. Ambiguous questions can return both current and historical values with a
note instead of guessing.

## 18. Graph visualization

The graph is projected from stored memories, relations and conflicts. Stored
relationships are authoritative. Optional semantic edges are computed per
request, drawn dashed, labelled as suggestions, and are never persisted as
`CONTRADICTS`/`SUPERSEDES`. Filters cover category, status and relationship type;
selecting a node opens details and related memories.

## 19. Testing

```bash
# Backend
cd backend && .venv/Scripts/python -m pytest -q     # 273 tests
# Frontend unit / component
cd frontend && npm test                             # 25 tests
# Frontend production build
cd frontend && npm run build
# Browser workflows (isolated database)
cd frontend && npm run test:e2e                     # 5 Playwright tests
```

Backend tests use mongomock and deterministic embedding doubles. E2E tests run
against `memorymesh_e2e` and never touch the demo database. Exact setup commands
and the workflow matrix are in [`docs/testing-guide.md`](docs/testing-guide.md).

## 20. Deployment

Recommended practical architecture:

- **Frontend:** Vercel static site (or the provided nginx container).
- **Backend:** Render Docker web service, health check `/ready`.
- **Database:** MongoDB Atlas.
- **AI:** CPU embeddings where memory allows; Ollama only if the host supports it.

Artifacts: `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`,
`render.yaml`, `frontend/vercel.json`, `frontend/nginx.conf`.

**Free-tier reality:** instances sleep, RAM is limited and model downloads can
exceed startup windows. The app supports degraded mode rather than pretending all
AI features are live. No deployment was performed or verified from this
workspace. Full steps and caveats: [`docs/deployment-guide.md`](docs/deployment-guide.md).

```bash
# Local full stack (Docker daemon required)
docker compose up --build
# Frontend http://localhost:8080 · API http://localhost:8000
```

## 21. Privacy considerations

MemoryMesh stores personal information by design. It is a single-workspace demo
with **no authentication or per-user isolation**. Do not put sensitive personal
data on a public deployment.

- Conversations and permanent memories are separate; deleting a conversation
  never deletes memories.
- Memories can be archived individually and keep their audit history.
- Rejected proposals never become active memories.
- Embeddings are generated locally; memory text is not sent to a hosted embedding
  API. If configured, Ollama is a local service.
- MongoDB stores plaintext records; there is no end-to-end encryption.
- Archived records and audit events are retained; "delete" is a soft archive, not
  complete erasure.

Full inventory and deletion behavior:
[`docs/privacy-and-data-handling.md`](docs/privacy-and-data-handling.md).

## 22. Known limitations

- No authentication or multi-user isolation; public deployments are shared demos.
- "Delete memory" archives; history/audit are retained by design.
- In-process rate limiting is per worker, not global.
- No embedded vector database; similarity is computed in-process over a bounded
  memory set. Fine for this MVP, not for millions of records.
- Ollama is optional and usually absent in cloud hosting; extraction quality in
  rule mode is narrower.
- Free hosting may not fit the embedding model; degraded mode is documented and
  surfaced in the UI.
- Reference resolution is heuristic, not full coreference.
- Intent classification is deterministic; the local model only disambiguates
  `UNKNOWN` and can never choose a destructive action.
- Deletion proposals target one exact memory; ambiguous requests ask for clarity.
- Chat approvals on standalone MongoDB use compensating rollback rather than a
  transaction.
- The graph's semantic edges are suggestions computed per request, not persisted.
- No end-to-end encryption and no guaranteed cryptographic erasure.
- The workspace is not a git repository; no commit or public deployment was made.

## 23. Future improvements

- Authentication, per-user workspaces and row-level ownership checks.
- Shared/distributed rate limiting and a proper vector index (FAISS/Qdrant).
- Multi-target deletion selection and bulk data controls with confirmation.
- Background job queue for embedding backfills and long analyses.
- Export/import of complete workspace archives with schema versioning.
- Optional managed LLM provider with explicit user consent and cost controls.
- End-to-end encryption design and a verifiable hard-delete workflow.
- Accessibility audit with automated axe checks and full keyboard traversal tests.

## 24. Documentation map

| Document | Contents |
| --- | --- |
| [`docs/architecture.md`](docs/architecture.md) | System, data, AI and deployment architecture |
| [`docs/api-documentation.md`](docs/api-documentation.md) | Implemented API reference |
| [`docs/deployment-guide.md`](docs/deployment-guide.md) | Atlas, Render, Vercel, Docker, backups |
| [`docs/environment-setup.md`](docs/environment-setup.md) | Every environment variable and mode |
| [`docs/testing-guide.md`](docs/testing-guide.md) | Unit, integration and E2E test setup |
| [`docs/privacy-and-data-handling.md`](docs/privacy-and-data-handling.md) | Stored data, retention, deletion |
| [`docs/troubleshooting.md`](docs/troubleshooting.md) | Common failures and fixes |
| [`docs/production-readiness.md`](docs/production-readiness.md) | Phase 8 audit findings and actions |
| [`docs/conversational-chat-architecture.md`](docs/conversational-chat-architecture.md) | Chat, context and proposal design |
| [`docs/semantic-retrieval-architecture.md`](docs/semantic-retrieval-architecture.md) | Embeddings and retrieval |
| [`docs/conflict-resolution-architecture.md`](docs/conflict-resolution-architecture.md) | Matching, temporal reasoning, decisions |
| [`docs/ai-extraction-architecture.md`](docs/ai-extraction-architecture.md) | Extraction pipeline and Ollama |
| [`backend/README.md`](backend/README.md) | Backend-specific setup and design |

## 25. Portfolio and demo

**GitHub description**

> Conflict-aware long-term memory for AI assistants: local semantic retrieval,
> cited answers, temporal reasoning, reviewed memory proposals and an interactive
> graph — FastAPI, React and MongoDB.

**Technology summary**

FastAPI · Python · MongoDB · React · TypeScript · Vite · Tailwind CSS ·
Sentence Transformers · Ollama (optional) · React Flow · Recharts · Pytest ·
Vitest · Playwright · Docker

**Demo walkthrough (5–7 minutes)**

1. **Dashboard** — live counts, conflict status, recent audit activity.
2. **Memory Explorer** — create a fact, open its detail, show history; archive it.
3. **AI Memory Chat** — ask "Which university am I studying at?", show citations,
   then ask a follow-up with "there" to demonstrate context.
4. **Memory proposal** — say "I started learning Elixir", show the extracted card,
   edit or approve it, and point out that nothing was saved before approval.
5. **Conflict resolution** — open Conflicts, compare two records, show the
   REPLACE/COEXIST decision and the preserved history.
6. **Graph and Timeline** — filter relationships, open a node, then show the
   append-only timeline.
7. **Settings / system status** — show full or degraded mode, model status, export.

**Suggested screenshots**

1. Dashboard overview
2. AI Memory Chat with citations
3. Memory Explorer detail and history
4. Conflict resolution comparison
5. Memory graph with relationship filters
6. Timeline of historical changes
7. Memory proposal approval card

Screenshots and a public demo URL are intentionally not fabricated here.

---

**License:** no license file is included; add one before distributing publicly.
