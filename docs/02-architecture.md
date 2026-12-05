# 02 — System Architecture

## 1. Architectural style

A **modular monolith**: one FastAPI process, one React SPA, one MongoDB database. Modules communicate through Python interfaces, not HTTP. This keeps deploy simple and code readable while making each concern replaceable.

```
┌──────────────────────────────────────────────────────────────────┐
│  Browser — React 18 SPA (Vite, TS, Tailwind, React Flow, Recharts)│
└───────────────┬──────────────────────────────────────────────────┘
                │ HTTPS / JSON  (fetch + TanStack Query)
┌───────────────▼──────────────────────────────────────────────────┐
│  FastAPI application  (app/main.py, lifespan-managed singletons)  │
│                                                                  │
│  api/v1  ── routers: memories · ingest · search · conflicts ·     │
│             graph · timeline · stats · health                    │
│                                                                  │
│  services                                                        │
│   ├─ extraction   (LLM → candidate memories)                     │
│   ├─ embedding    (sentence-transformers, cached, batched)        │
│   ├─ similarity   (cosine, candidate generation)                  │
│   ├─ conflict     (rules → LLM adjudication → policy)             │
│   ├─ memory       (lifecycle, versioning, repository)             │
│   ├─ retrieval    (hybrid search, re-rank, context assembly)      │
│   ├─ graph        (NetworkX projections)                          │
│   └─ audit        (append-only event log)                         │
└───────────────┬──────────────────────────────────────────────────┘
                │ Motor (async pymongo)
┌───────────────▼──────────────────────────────────────────────────┐
│  MongoDB Atlas: users · sessions · messages · memories ·          │
│  memory_versions · memory_relations · conflicts · audit_log       │
│  + Atlas Vector Search index on memories.embedding                │
└──────────────────────────────────────────────────────────────────┘
        ▲
        └── external: LLM provider (extraction + adjudication)
```

### Why not microservices / multi-agent
Extraction, conflict detection and retrieval share one schema and one transaction boundary. Splitting them buys nothing at this scale and multiplies failure modes. Only two external calls exist (LLM, embeddings), both behind interfaces.

## 2. Backend component responsibilities

| Module | Owns | Must not |
| --- | --- | --- |
| `api/` | HTTP parsing, status codes, dependency injection | Contain business logic |
| `services/extraction` | Text → `CandidateMemory[]`, prompt + JSON validation | Write to the DB |
| `services/embedding` | Text → 384-d vectors, batching, model lifecycle | Know about memories |
| `services/conflict` | Candidate vs existing → `ConflictDecision` | Persist state directly |
| `services/memory` | Application of decisions, versioning, invariants | Call the LLM |
| `services/retrieval` | Query → ranked, cited memories + context string | Mutate data |
| `services/graph` | Projections, traversal, clusters | Store graph state |
| `repositories/` | Mongo queries and index-aware access | Business rules |

**Dependency direction:** `api → services → repositories → db`. Cross-service calls go downward only; `conflict` receives data, it does not query Mongo itself (it gets candidates via a small `CandidateProvider` protocol implemented by `memory`).

## 3. Two coordinates of one request

**Write path (ingest):**
```
POST /ingest
  → ExtractionService (LLM, strict JSON)
  → EmbeddingService (batch, one model call per batch)
  → MemoryService: find candidates (exact key + vector top-k)
  → ConflictDetector: relation type + score
  → ConflictResolver: action + confidence
  → MemoryService.apply(): create/replace/modify/coexist/reject
  → RelationWriter + AuditWriter
  → IngestResult (per-candidate outcome, for UI "what happened" panel)
```

**Read path (ask / search):**
```
GET /search?q=...&as_of=...
  → parse filters/scope
  → VectorSearch (Atlas $vectorSearch, numCandidates=8×k)
  → optional relation expansion (1 hop, bounded)
  → ReRank (similarity, recency, confidence, importance, scope match)
  → assemble token-budgeted context with citations
```

## 4. Backend folder structure

```
backend/
├─ app/
│  ├─ main.py                     # app factory, CORS, routers, lifespan
│  ├─ core/
│  │  ├─ config.py                # pydantic-settings, env parsing
│  │  ├─ logging.py               # structured JSON logs + request id
│  │  ├─ errors.py                # AppError hierarchy, exception handlers
│  │  └─ constants.py             # enums: Action, MemoryStatus, RelationType
│  ├─ db/
│  │  ├─ mongo.py                 # AsyncIOMotorClient, connect/close
│  │  ├─ indexes.py               # idempotent index + vector index setup
│  │  └─ seed.py                  # demo user + optional sample memories
│  ├─ schemas/                    # Pydantic v2 request/response models
│  │  ├─ memory.py                # MemoryCreate, MemoryRead, MemoryPatch
│  │  ├─ ingest.py                # IngestRequest, IngestResult, CandidateOutcome
│  │  ├─ conflict.py              # ConflictRead, ResolveRequest
│  │  ├─ search.py                # SearchRequest, SearchHit, ContextResponse
│  │  ├─ graph.py                 # GraphNode, GraphEdge, GraphResponse
│  │  └─ common.py                # Page, ErrorBody, IdResponse
│  ├─ models/                     # domain types + document dataclasses
│  │  ├─ memory.py                # Memory, MemoryVersion, MemorySource
│  │  ├─ conflict.py              # Conflict, ConflictDecision
│  │  └─ relation.py              # MemoryRelation
│  ├─ repositories/
│  │  ├─ memory_repo.py
│  │  ├─ conflict_repo.py
│  │  ├─ relation_repo.py
│  │  ├─ session_repo.py
│  │  └─ audit_repo.py
│  ├─ services/
│  │  ├─ extraction/
│  │  │  ├─ extractor.py          # FactExtractor (interface + LLM impl)
│  │  │  ├─ prompts.py            # versioned prompt templates
│  │  │  └─ normalizer.py         # predicate/entity canonicalization
│  │  ├─ embedding/
│  │  │  └─ embedder.py           # SentenceTransformer singleton + cache
│  │  ├─ similarity/
│  │  │  └─ cosine.py
│  │  ├─ conflict/
│  │  │  ├─ detector.py           # relation classification
│  │  │  ├─ resolver.py           # action selection policy
│  │  │  └─ rules.py              # deterministic fast-path rules
│  │  ├─ memory/
│  │  │  ├─ service.py            # ingest orchestration, apply decisions
│  │  │  └─ lifecycle.py          # valid_to, version bumps, invariants
│  │  ├─ retrieval/
│  │  │  ├─ retriever.py          # hybrid search
│  │  │  ├─ ranker.py             # weighted scoring
│  │  │  └─ context.py            # token-budgeted context builder
│  │  ├─ graph/
│  │  │  └─ builder.py            # NetworkX graph + projection
│  │  └─ audit/
│  │     └─ service.py
│  ├─ api/v1/
│  │  ├─ router.py                # aggregates sub-routers under /api/v1
│  │  ├─ memories.py
│  │  ├─ ingest.py
│  │  ├─ search.py
│  │  ├─ conflicts.py
│  │  ├─ graph.py
│  │  ├─ timeline.py
│  │  ├─ stats.py
│  │  └─ deps.py                  # get_db, get_services, current_user
│  └─ llm/
│     ├─ client.py                # thin provider wrapper, retries, JSON mode
│     └─ json_repair.py           # validate/repair model JSON
├─ tests/
│  ├─ unit/                       # resolver, detector, temporal, ranker
│  ├─ integration/                # API + repo against test DB
│  ├─ fixtures/                   # json scenarios, golden expected outputs
│  └─ conftest.py
├─ requirements.txt
├─ pyproject.toml                 # ruff + pytest config
└─ .env.example
```

Rules enforced by review: routers ≤ 60 lines per handler; no raw Mongo calls in services; every service constructor takes explicit dependencies.

## 5. Frontend folder structure

```
frontend/
├─ src/
│  ├─ main.tsx
│  ├─ App.tsx                      # Router + AppShell + QueryClientProvider
│  ├─ app/
│  │  ├─ router.tsx
│  │  └─ providers.tsx
│  ├─ pages/
│  │  ├─ DashboardPage.tsx         # KPIs, recent activity, action mix chart
│  │  ├─ MemoriesPage.tsx          # filterable table, status/type facets
│  │  ├─ MemoryDetailPage.tsx      # fact card, provenance, version timeline
│  │  ├─ IngestPage.tsx            # paste text → extraction/decision results
│  │  ├─ ConflictsPage.tsx         # review queue + override
│  │  ├─ GraphPage.tsx             # React Flow canvas + filters + minimap
│  │  └─ AskPage.tsx               # query, as-of date, cited answer
│  ├─ components/
│  │  ├─ layout/                   # Sidebar, Topbar, PageHeader, Shell
│  │  ├─ ui/                       # Button, Card, Badge, Input, Select,
│  │  │                            # Table, Tabs, Dialog, Tooltip, Skeleton,
│  │  │                            # EmptyState, Toast, StatTile
│  │  ├─ memory/                   # MemoryRow, MemoryCard, StatusBadge,
│  │  │                            # ConfidenceMeter, ProvenanceList,
│  │  │                            # VersionTimeline, ActionBadge
│  │  ├─ conflict/                 # ConflictCard, ActionPicker, DiffView
│  │  ├─ graph/                    # MemoryNode, RelationEdge, GraphToolbar,
│  │  │                            # Legend
│  │  └─ charts/                   # ActionMixChart, TimelineChart, StatsChart
│  ├─ lib/
│  │  ├─ api/
│  │  │  ├─ client.ts              # fetch wrapper, error normalization
│  │  │  ├─ endpoints.ts           # typed functions per endpoint
│  │  │  └─ queries.ts             # TanStack Query hooks + invalidation map
│  │  ├─ types/                    # Memory, Conflict, Graph, ApiError
│  │  ├─ format.ts                 # dates, relative time, confidence
│  │  └─ graphLayout.ts            # dagre/elk layout → React Flow nodes
│  ├─ styles/
│  │  ├─ index.css                 # @tailwind layers + base styles
│  │  └─ tokens.css                # CSS variables (see §7)
│  └─ hooks/                       # useDebounce, useMediaQuery, useFilters
├─ index.html
├─ tailwind.config.ts
├─ vite.config.ts
├─ tsconfig.json
└─ package.json
```

**State:** server state via TanStack Query (single source of truth), UI state local or in URL search params (filters are shareable/bookmarkable), no global store until proven necessary. **Type safety:** hand-written types mirroring Pydantic schemas; optionally generate later.

## 6. Cross-cutting concerns

- **Config**: `pydantic-settings`, `.env` + `.env.example`; no secrets in repo.
- **Errors**: `AppError(code, message, status)` → `{"error": {"code", "message", "details"}}`; FastAPI validation errors normalized to the same envelope.
- **IDs**: `ObjectId` stringified at the boundary; new IDs as `uuid4().hex` for stable client-side references.
- **Logging**: JSON lines with `request_id`, `user_id`, `duration_ms`, `stage`; no memory content in logs at INFO (PII caution).
- **CORS**: dev origins `http://localhost:5173` and `127.0.0.1:5173` only.
- **User scoping**: every repository method requires `user_id`; demo user from settings, `X-User-Id` override in dev only.
- **Time**: UTC everywhere (`datetime.now(UTC)`), ISO-8601 strings in JSON.

## 7. Design system

**Principles:** calm, dense, high-contrast; hierarchy through type and spacing, not color; color only for meaning (status/actions); motion only for state change.

### Color tokens (CSS variables, dark-first)

| Token | Value | Use |
| --- | --- | --- |
| `--bg` | `#0A0A0B` | App canvas |
| `--surface-1` | `#101012` | Sidebar, cards |
| `--surface-2` | `#16161A` | Table hover, inputs |
| `--surface-3` | `#1D1D22` | Popovers, active rows |
| `--border` | `#26262C` | 1 px hairlines |
| `--border-strong` | `#34343C` | Focused inputs |
| `--text` | `#ECECEF` | Primary |
| `--text-muted` | `#9494A0` | Secondary, labels |
| `--text-faint` | `#6A6A76` | Meta, timestamps |
| `--accent` | `#7C6CF6` | Primary action, active nav (violet) |
| `--accent-hover` | `#8F81F8` | Hover |
| `--replace` | `#F5A524` | REPLACE (amber) |
| `--modify` | `#4C8DFF` | MODIFY (blue) |
| `--coexist` | `#2DD4A7` | COEXIST (teal) |
| `--reject` | `#F2555A` | REJECT (red) |
| `--success` | `#3FB950` | Active memory |
| `--warning` | `#D9A441` | Pending review |

Surfaces are **opaque**. Elevation = `1px solid var(--border)` + `0 1px 2px rgba(0,0,0,.4)`. No `backdrop-filter`, no translucent panels.

### Typography
- UI: **Inter** (`400/500/600`), feature settings for legibility: `-0.011em` tracking on headings.
- Mono: **JetBrains Mono** for IDs, scores, timestamps, diff lines.
- Scale: `12 / 13 / 14 / 16 / 20 / 24 / 30 / 38` px; body 14, table 13, labels 12 uppercase `0.06em` tracking.
- Numbers: `tabular-nums` in tables and charts.

### Spacing, radius, layout
- Spacing scale 4 px base: `4/8/12/16/24/32/48/64`.
- Radius: `6px` controls, `10px` cards, `999px` badges.
- Shell: fixed 240 px sidebar (collapsible to 64 px under 1024), 56 px topbar, max content width 1440 px, 24 px gutters.
- Grid: 12-col; dashboard KPI row 4-up ≥1280, 2-up ≥768, stacked below.

### Component conventions
- **Status badge**: dot + label (`active`, `superseded`, `historical`, `rejected`, `pending`).
- **Action badge**: monospace action name, tinted border and 12 % background of its semantic color.
- **Confidence**: thin 4 px meter + numeric `0.87`; never color alone.
- **Graph node**: 220×auto card — predicate (muted), object (medium), confidence bar; border color by status; superseded nodes at 40 % opacity with strikethrough value.
- **Edge styling**: supersedes = solid arrow, conflicts_with = dashed red, coexists_with = dotted teal, same_topic = faint grey.

### Charting (Recharts)
- Palette from semantic tokens; grid `#1E1E24`; axes muted; no 3D, no gradients in bars; tooltips on `--surface-3`.
- Charts used: action mix (stacked bar), memories over time (area), confidence distribution (histogram), conflict rate (line).

### Accessibility & responsiveness
- Focus rings 2 px `--accent` at 2 px offset; all icons paired with labels or `aria-label`.
- Motion 150 ms ease-out for enter, 0 ms for table updates.
- Tables collapse to cards below 768 px; graph offers list view fallback.

## 8. Deployment topology (target)

- Frontend: static build (Vercel / Netlify / Cloudflare Pages).
- Backend: single container (Render / Railway / Fly) with the embedding model baked into the image; no GPU.
- Database: Atlas M0 with Vector Search enabled (verify availability; see risks R2).
- Health endpoint `/api/v1/health` performs a ping and reports model warm state.
