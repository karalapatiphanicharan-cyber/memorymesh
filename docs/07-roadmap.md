# 07 — Implementation Roadmap

Phases are vertical slices with explicit exit criteria. Each ends in a working app, not a half-migrated state. Estimated for one developer, part-time resume pace.

**Ordering rationale:** data model and invariants first (everything depends on them), then the AI write path, then conflict logic (where tests matter most), then retrieval (needs correct intervals), then UI (needs real data), then polish. The graph and dashboard are last because they are projections — cheap once the model is right.

---

## Phase 1 — Architecture & Planning ✅ *complete*

**Deliverables**
- This documentation set: requirements, architecture, data model, API spec, engine algorithms, testing strategy, roadmap, risks.
- Stack decisions and folder structures fixed.
- Open decisions recorded in [`08-risks.md`](08-risks.md).

**Exit criteria:** architecture reviewable end-to-end; no code written yet.

---

## Phase 2 — Foundation & Data Layer *(next, awaiting approval)*

**Backend**
- Scaffold `backend/` per `02-architecture.md`; `main.py` app factory, CORS, `/api/v1/health`.
- `core/config.py` (pydantic-settings), `.env.example`, structured logging, `AppError` + handlers.
- Mongo connection (Motor) with lifespan management; `db/indexes.py` creating every index from `03-data-model.md` (vector index created manually/scripted, detected if absent).
- Pydantic schemas + domain models for memory, conflict, relation, audit, common page/error.
- `memory_repo`, `conflict_repo`, `relation_repo`, `audit_repo`, `session_repo` — user-scoped, typed, no raw dict leakage.
- `MemoryService` with lifecycle invariants (is_current, versioning, dedupe key) and manual CRUD: `POST/PATCH/DELETE/GET /memories`, `GET /memories/{id}/history` (versions only), `GET /stats` (totals only).
- Seed script: demo user + 2 sessions.

**Frontend**
- Scaffold Vite + React + TS + Tailwind; design tokens in `tokens.css`; `tailwind.config.ts` mapped to tokens.
- Shell: Sidebar, Topbar, PageHeader, route skeleton for all pages, 404.
- UI primitives: Button, Card, Badge, Input, Select, Table, Tabs, Dialog, Skeleton, EmptyState, StatTile.
- `lib/api/client.ts` + typed endpoints + TanStack Query provider.
- MemoriesPage (real table + filters), MemoryDetailPage (fact card + provenance, no history timeline yet).

**Exit criteria**
- `ruff` + `pytest` (repository/service unit tests) green; `npm run typecheck && npm run build` green.
- A memory can be created, listed, filtered, edited (version bumps), archived — via UI against the API.
- All indexes verified with `db.collection.getIndexes()`.
- Design system renders a coherent dark shell at 1440 / 1024 / 390 px.

---

## Phase 3 — Extraction & Embeddings

**Backend**
- `llm/client.py`: provider wrapper, JSON mode, retry, timeout, token accounting.
- `extraction/prompts.py` (versioned), `extractor.py`, `json_repair.py`, Pydantic validation + one repair retry.
- `normalizer.py` + predicate registry (~40 predicates) + alias table.
- `temporal.py` relative-date resolver with the expression table.
- `embedder.py`: `all-MiniLM-L6-v2` singleton, batch encode, `lru_cache` on text hash, lazy load on lifespan startup.
- `POST /ingest` with `auto_apply` and **NOOP path only** (store every candidate as new; no conflict logic yet). Idempotency via `text_hash`.
- `POST /sessions`, `GET /sessions/{id}`; messages persisted with turn index.

**Frontend**
- IngestPage: textarea, session picker, submit → outcome list (candidate, stored/skipped, confidence, source span).

**Tests:** normalizer unit suite; extraction contract tests with `FakeExtractor`; one live smoke test (`-m live`) proving real JSON parses.

**Exit criteria:** paste a 6-fact paragraph → 6 active memories with embeddings (384-d verified), correct canonical predicates, no duplicate on resubmit. Ingest p50 < 4 s.

---

## Phase 4 — Conflict Detection & Resolution *(the core phase)*

**Backend**
- `similarity/cosine.py`, `VectorSearch` protocol with Atlas implementation + local cosine fallback.
- Candidate retrieval in `memory/service.py`: exact key + vector top-5 union.
- `conflict/detector.py` (relation matrix), `rules.py` (semantic helpers: refinement, scope disjointness, cue detection).
- `conflict/resolver.py` (policy table, decision confidence, thresholds) + LLM adjudicator for the ambiguity band.
- Apply semantics for all four actions with transactions and compensating fallback; version rows; relations.
- `GET /conflicts`, `GET /conflicts/{id}`, `POST /conflicts/{id}/resolve`.
- `POST /memories` runs the same pipeline (no silent overwrite).

**Frontend**
- ConflictsPage: review queue with side-by-side diff, action picker, override dialog.
- IngestPage outcome rows now show REPLACE / MODIFY / COEXIST / REJECT / NOOP with rationale and confidence.

**Tests:** detector matrix, policy table, determinism, all four apply-path integration tests, override flow, golden scenarios 1–5.

**Exit criteria:** the canonical demo — "I live in Bangalore" then "I moved to Berlin" — yields REPLACE, correct history, and an as-of query placeholder. Conflict precision ≥ 0.85 on reviewed golden cases.

---

## Phase 5 — Temporal Reasoning & Retrieval

**Backend**
- `valid_from/valid_to` assignment for all actions; temporal backfill; past-tense handling; cycle guard.
- `POST /search`: vector + lexical union, weighted re-rank, MMR, `score_parts`, relation expansion.
- `retrieval/context.py`: token-budgeted context assembly with `[current]` / `[previously]` / `[sources]`.
- `GET /timeline`, `include_history`, `as_of` on `/memories`.
- `GET /memories/{id}/history` extended with audit events.

**Frontend**
- AskPage: query input, `as_of` date picker, hits table with score breakdown, context preview, citation chips.
- MemoryDetailPage: version timeline + validity bar (interval visualization).
- MemoriesPage: history toggle and status facets.

**Tests:** temporal unit table, as-of integration across a 3-step chain, ranking monotonicity, golden `as_of` assertions, scenarios 6–12.

**Exit criteria:** asking "where did I live in May 2025" returns the superseded value with its interval; "today" returns the current one. Retrieval hit@5 ≥ 0.85; p95 ≤ 800 ms.

---

## Phase 6 — Graph & Dashboard

**Backend**
- `graph/builder.py`: NetworkX projection, focus/depth ego graph, deterministic `max_nodes` truncation, communities, centrality, supersession chains.
- `GET /graph`, `GET /graph/clusters`; `same_topic` edges materialized at ingest (top-3, capped).
- `GET /stats` full: action mix, per-day series, confidence histogram, recent activity, conflict rate.

**Frontend**
- GraphPage: React Flow canvas, custom `MemoryNode` (status border, confidence bar, truncated object), edge styles per type, minimap, controls, filters (status/type/scope), legend, focus-on-click, side panel with memory summary.
- DashboardPage: 4 KPI tiles, action-mix stacked bar, memories-over-time area chart, confidence histogram, recent activity list.
- `graphLayout.ts` (dagre) with a force layout toggle.

**Tests:** graph projection vs stored relations, truncation, cluster stability on a fixed fixture; chart data-shape unit tests; one visual smoke of GraphPage with 50 seeded nodes.

**Exit criteria:** 250-node graph renders and pans smoothly (< 16 ms during drag on a mid-range laptop); every edge click shows its conflict rationale.

---

## Phase 7 — History, Audit & Polish

- Audit log view (`/timeline` UI), export JSON of a memory's full history.
- Toast/loading/error states everywhere; optimistic updates only for tags/importance.
- Confidence & importance editing with audit trail; archive/restore.
- Accessibility pass: focus order, aria labels, contrast check, keyboard graph navigation.
- Responsive pass at 1024 / 768 / 390; tables → cards.
- Empty states with seeded demo data; skeleton loaders.
- *(Stretch)* `POST /ask` with grounded answers + refusal path; chat-style ingest panel.

**Exit criteria:** no console errors; every mutation produces a visible audit entry; the demo script runs start to finish in under 4 minutes.

---

## Phase 8 — Evaluation, Hardening, Deploy

- `scripts/eval.py` producing the metric table; README performance section.
- Error-path tests (LLM down, embedding failure, DB timeout) and graceful degradation.
- Rate limiting + request-size limits; log redaction of memory content at INFO.
- Dockerfile for backend (model baked in, no GPU); frontend static build; deploy to Render/Railway + Vercel/Netlify; Atlas production DB with vector index.
- README: architecture diagram, screenshots, demo script, known limitations, what was deliberately not built.

**Exit criteria:** public demo URL works from a cold load; health check green; seeded demo dataset loads in one command; eval metrics documented honestly.

---

## Dependency graph

```
Phase 2 ──► Phase 3 ──► Phase 4 ──► Phase 5 ──► Phase 6 ──► Phase 7 ──► Phase 8
   │           │           │           │
   └───────────┴───────────┴───────────┴──► UI pages built incrementally per phase
```

No phase requires a later one. Phase 6 UI can start on seeded fake data if Phase 4 slips, but the graph endpoint needs Phase 4 relations.

## Effort estimate (solo, part-time)

| Phase | Focus | Days |
| --- | --- | --- |
| 2 | Foundation + data layer + shell | 3–4 |
| 3 | Extraction + embeddings | 3 |
| 4 | Conflict engine | 5 |
| 5 | Temporal + retrieval | 3–4 |
| 6 | Graph + dashboard | 4 |
| 7 | History/audit + polish | 3 |
| 8 | Eval + deploy | 2 |
| | **Total** | **23–25** |

## Cut list (if time runs short)

Drop in this order: `/ask` → graph clusters/centrality → MMR diversity → live eval suite → Playwright test → GraphPage force layout. **Never cut:** audit trail, `as_of` retrieval, conflict review UI — they are the thesis of the project.

## Approval gate

Phase 2 starts only on explicit approval of this plan. Changes to the data model after Phase 2 require a documented migration note in `03-data-model.md`.
