# 08 — Risks, Dependencies & Decisions

## 1. Technical risks

| # | Risk | Prob. | Impact | Mitigation | Detect by |
| --- | --- | --- | --- | --- | --- |
| R1 | **Atlas Vector Search unavailable** on the chosen cluster tier, or the index cannot be created from the app | M | High | Scripted index creation + startup capability check; `VectorSearch` protocol with a local cosine fallback over a user-filtered candidate set (fine to ~5 000 memories) | Phase 2 smoke script |
| R2 | **LLM returns malformed or over-eager JSON** (invented facts, multiple assertions merged, wrong predicate) | H | High | Strict Pydantic schema, one repair retry, temperature 0, few-shot examples with negatives, `extractor_version` stamping, fake-extractor unit tests, live eval suite | Phase 3 contract tests |
| R3 | **Embedding model cold start** — first request downloads ~90 MB and blocks for seconds; RAM ~250–400 MB with torch | H | M | Preload in FastAPI lifespan (blocking warm-up with a health flag), bake weights into the Docker image, `HF_HOME` inside the project, batch encode, cache by text hash | Phase 3 startup timing |
| R4 | **Conflict false positives** — normal conversational nuance ("I usually work from home" vs "I work from the office") flagged as contradiction | H | High | Predicate registry (`functional` vs `multi_valued`), hedge/qualifier detection, ambiguity band routed to LLM, threshold-gated auto-apply, conservative `pending_review` fallback | Phase 4 golden set |
| R5 | **Scope inference wrong**, producing COEXIST where REPLACE is correct (or vice versa) | M | M | Scope is soft; explicit user markers win; UI lets the user override; every decision stores features so errors are diagnosable | Phase 4 review queue |
| R6 | **Multi-document transactions unsupported/limited** on the free tier | M | M | Single-collection-first write ordering + compensating cleanup flagged in audit; verify in Phase 2 before relying on transactions | Phase 2 integration test |
| R7 | **Latency/cost** — 2 LLM calls per ingest (extract + adjudicate) | M | M | Rules fast-path avoids adjudication in ~70 % of cases; ≤ 8 candidates per ingest; per-ingest token budget; cache identical text | Phase 4 latency log |
| R8 | **Predicate ontology drift** — new phrasings create parallel keys (`lives_in` vs `resides_in`) | H | M | Alias table grown by an "unregistered predicate" report; unknown predicates treated as multi-valued (never auto-supersede); seed registry reviewed before demo | Phase 3 + weekly review |
| R9 | **Relative date parsing errors** (timezones, "last month" at month boundaries) | M | M | Fixed `asserted_at` in tests, UTC only, granularity stored, raw expression preserved, LLM dates sanity-validated | Phase 5 unit table |
| R10 | **Graph payload too large** — hundreds of nodes freeze React Flow | M | M | `max_nodes` cap (default 250, hard 500), ego-graph focus, deterministic centrality truncation, `truncated` flag, list-view fallback | Phase 6 perf check |
| R11 | **Free-tier backend RAM too low** for torch | M | M | 512 MB is tight → use a 1 GB instance, or ONNX Runtime / `sentence-transformers` with `torch` CPU-only; last resort: precomputed embeddings via a lightweight hosted endpoint (documented trade-off) | Phase 8 deploy |
| R12 | **Windows dev friction** (venv paths, long path limits, torch install) | M | L | POSIX-style commands in docs, `.venv/Scripts/activate` documented, `requirements.txt` pinned, Dockerfile as the reproducible path | Phase 2 setup |
| R13 | **Hackathon scope creep** — chat agent, auth, multi-user, document ingestion creeping in | H | High | Explicit non-goals in `01-requirements.md`; cut list in roadmap; approval gate per phase | Phase review |
| R14 | **Demo data too clean** — works on curated examples, breaks on real text | M | High | Golden scenarios include negation, hedging, backfill, multi-fact turns; live eval before demo; a "messy paragraph" fixture | Phase 4–5 eval |

## 2. External dependencies

| Dependency | Needed for | Fallback |
| --- | --- | --- |
| MongoDB Atlas cluster + URI | Everything persistent | Local MongoDB 7 via Docker (no Vector Search → cosine fallback path gets exercised) |
| Atlas Vector Search index | Semantic candidate generation | Local cosine over user-scoped candidates |
| LLM API key + credits | Extraction, adjudication, (optional) answers | `FakeExtractor` for tests; manual memory entry via `POST /memories`; a small local model is *not* recommended (quality cliff on JSON) |
| `all-MiniLM-L6-v2` weights | Embeddings | Cached in image; no network at runtime |
| Node 20+, Python 3.11+ | Toolchain | Pinned in README / `.nvmrc` / `pyproject.toml` |
| npm packages: TanStack Query, React Flow (`@xyflow/react`), Recharts, dagre | Frontend | React Flow + Recharts are required; TanStack Query is strongly recommended |
| Free-tier hosting account | Public demo | Local-only demo (screen recording) |

## 3. Decisions taken

| Decision | Choice | Rationale |
| --- | --- | --- |
| Architecture | Modular monolith | One schema, one transaction boundary; microservices add failure modes with zero benefit |
| AI agents | One LLM, called twice (extract, adjudicate) | Deterministic, debuggable, cheap; agents would hide the decision logic that is the product |
| Conflict decision | Rules first, LLM only in the ambiguity band | Determinism, speed, low cost, testability |
| Duplicates | `NOOP`, not `REJECT` | `REJECT` means "not credible"; a duplicate is credible but redundant. Four actions stay reserved for real conflicts |
| Temporal model | Two axes (valid time + transaction time), half-open intervals | Enough for the demo, standard, no bitemporal over-engineering |
| Graph storage | Relations in Mongo, NetworkX projections on demand | No drift, no stale graph state |
| Auth | None; single demo user, `user_id` enforced server-side | Explicit non-goal; schema stays multi-tenant-safe |
| Vector store | Atlas Vector Search + local cosine fallback | Meets the required stack, survives tier limits |
| Chat UI | Not in the first build; `/ask` is a stretch phase | Extraction + conflict resolution is the thesis, not conversation |
| Frontend state | TanStack Query for server state, URL params for filters | Avoids a hand-rolled global store |

## 4. Open questions (resolve before or during Phase 2)

1. **LLM provider** — which model for extraction and adjudication? (Needs reliable JSON mode, low latency, free/cheap credits.) Blocks Phase 3, not Phase 2.
2. **Atlas tier** — confirm Vector Search availability on the chosen free cluster; if not, decide whether to use a paid tier or the cosine fallback for the demo. Blocks only the retrieval implementation path.
3. **Demo narrative** — confirm the 8-turn scripted story (relocation, correction, work/home, hallucination) so seed data and screenshots match the resume write-up.
4. **Backend host** — confirm 1 GB RAM availability for the embedding model, or accept ONNX/quantized model.
5. **Importance decay** — is time-based importance decay wanted, or is importance user-set only? (Current plan: user-set only, no decay.)

## 5. What could go wrong in the resume review

- **Over-claiming.** Every performance number in the README must come from `scripts/eval.py` or a measured latency log, with the dataset size stated.
- **"Just a vector store".** The differentiator must be visible in the UI: the conflict review queue and the four-action audit trail. If those are not prominent, the project reads as a RAG demo.
- **Unbounded prompt engineering.** Prompts are versioned and their behavior is covered by fixtures; otherwise reviewers cannot tell whether quality comes from the system or from hand-tuned examples.
