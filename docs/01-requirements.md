# 01 — Requirement Analysis

## 1. Problem statement

A long-term AI memory layer must answer three questions that plain vector search cannot:

1. **What does the system believe now?** — one authoritative value per (subject, predicate, scope).
2. **What did it believe before, and when did that change?** — history, not overwritten rows.
3. **Which belief applies to this request?** — context-scoped retrieval, not "top-k most similar strings".

MemoryMesh makes the *decision* between adding, replacing, amending, coexisting and rejecting an explicit, stored, auditable artifact. That decision record is the product's differentiator.

## 2. Users and primary flows

Single demo user for the hackathon (multi-tenant-safe schema, no auth service).

| Flow | Actor | Outcome |
| --- | --- | --- |
| **Ingest** | User pastes a conversation turn / note | Facts extracted, deduplicated, conflicts resolved, memories stored |
| **Review** | User inspects the memory browser | Current facts, their sources and confidence |
| **Audit** | User opens a memory's history | Full timeline: what changed, when, why, by which action |
| **Explore** | User opens the graph | Which memories supersede, conflict with or coexist with each other |
| **Ask** | User asks a question | Context-aware answer built from current (or as-of-date) memories |
| **Resolve** | User overrides an automatic decision | Conflict marked `overridden`, memories repaired |

## 3. Functional requirements

### FR-1 Intelligent memory storage
- Store memories as atomic, typed assertions (subject / predicate / object) plus the original natural-language span.
- Every memory carries status, confidence, importance, source, timestamps and version.
- Memories are never physically overwritten by the pipeline; state changes are versioned.

### FR-2 AI-based fact extraction
- Convert free text (chat turn, note, document chunk) into zero or more candidate memories.
- Extraction returns strict JSON: `subject`, `predicate`, `object`, `memory_type`, `temporal_hint`, `confidence`, `source_span`, `entities`.
- Must handle: durable facts, preferences, goals, relationships, events, opinions, negations, hedges ("I think", "maybe") and past-tense statements ("I used to live in Delhi").

### FR-3 Semantic similarity detection
- Embed every memory (content + normalized triple) with `all-MiniLM-L6-v2` (384-d, cosine).
- Detect near-duplicates at ≥ 0.90 similarity and topical neighbours at ≥ 0.70.
- Similarity is a *candidate generator*, never the decision maker.

### FR-4 Contradiction detection
- Detect same-`(subject, predicate, scope)` memories with incompatible objects.
- Handle value types: locations, dates, numbers, booleans, lists, free text.
- Distinguish **contradiction** from **refinement** ("loves coffee" → "loves flat whites"), **addition** (new predicate) and **negation flip**.
- Produce a typed relation with a numeric score and a human-readable rationale.

### FR-5 Memory resolution (REPLACE / MODIFY / COEXIST / REJECT)
- Choose exactly one action per conflict, deterministically given the same inputs and policy config.
- Record the decision, the evidence, the detector method (rule vs LLM), and the confidence.
- Auto-apply above threshold; below threshold, queue as `pending_review` for the user.

### FR-6 Temporal reasoning and history
- Each memory has a **validity interval** (`valid_from`, `valid_to`) and a **recording time** (`created_at`).
- Support point-in-time queries: "Where did the user live as of 2025-06-01?"
- Superseded memories remain queryable as history (`include_history=true`).

### FR-7 Context-aware retrieval
- Hybrid retrieval: metadata filters → vector candidates → relation-aware expansion → weighted re-rank → token-budgeted context assembly.
- Scopes (personal / work / project / time) influence ranking and disambiguation.
- Return citations (memory id, source snippet) with every retrieved item.

### FR-8 Memory relationship graph
- Persist typed edges: `supersedes`, `superseded_by`, `conflicts_with`, `coexists_with`, `same_topic`, `derived_from`.
- Build a bounded per-user subgraph with NetworkX for traversal, cluster detection and stats.
- Serve nodes/edges in a React Flow-compatible shape with layout hints.

### FR-9 Source provenance and confidence
- Every memory links to `source.session_id`, `message_id`, raw span, extractor version, model name.
- Confidence = extraction confidence × source reliability, adjusted by corroboration and user confirmation.
- Provenance is displayed in the UI and returned in API responses.

### FR-10 History and audit trail
- Append-only `audit_log` for every state transition (`created`, `extracted`, `conflict_detected`, `action_applied`, `overridden`, `archived`).
- Memory detail page shows a vertical timeline; export as JSON.

## 4. Non-functional requirements

| Attribute | Target |
| --- | --- |
| Ingest latency | ≤ 4 s p50 for a 500-token turn (extraction LLM dominated) |
| Retrieval latency | ≤ 300 ms p50, ≤ 800 ms p95 |
| Graph render | ≤ 400 nodes / 900 edges smooth on a mid-range laptop |
| Determinism | Same input + same policy ⇒ same action (temperature 0, stable sort keys) |
| Testability | LLM and embedder behind interfaces; core algorithms testable with fakes |
| Cost | ≤ $0.02 per ingest at hackathon volume; embeddings local and free |
| Portability | Runs on Windows locally; deployable backend without GPU |
| Accessibility | Keyboard-navigable dashboard, ≥ 4.5:1 contrast on body text |

## 5. Design requirements (UI)

- Premium dark theme: near-black canvas, layered neutral surfaces, one accent hue, semantic status colors.
- Minimal modern SaaS dashboard: sidebar + topbar shell, dense tables, generous whitespace, no gradients-as-decoration.
- Professional typography: Inter (UI) + JetBrains Mono (IDs, scores, timestamps).
- **No glassmorphism**: solid surfaces, 1 px borders, subtle elevation shadows only.
- Responsive: 1440 desktop → 1024 laptop → 768 tablet (stacked) → 390 mobile (cards instead of tables).
- Consistent design system: tokens for color, spacing, radius, type scale, status colors, motion.

Details in [`02-architecture.md` §7](02-architecture.md).

## 6. Scope decisions

**In scope (hackathon):** single user, text ingestion, one LLM, local embeddings, Atlas persistence, dashboard + graph + timeline + conflict review.

**Deliberately out of scope:** multi-agent orchestration, microservices, message queues, real auth/OAuth, multi-language embeddings, fine-tuning, file/PDF ingestion, mobile app, real-time collaboration, vector DB other than Atlas.

**Stretch (only after core works):** conversational chat endpoint with memory-grounded answers, eval dashboard, CSV/JSON export, memory importance decay.

## 7. Success criteria

1. The demo scenario works end-to-end: ingest 6–8 turns that include a move, a correction, a coexisting scope and one hallucinated contradiction → all four actions appear in the audit trail with correct final state.
2. As-of query returns the historical value; current query returns the new one.
3. Conflict precision on the golden dataset ≥ 0.85, recall ≥ 0.80.
4. Retrieval hit@5 ≥ 0.85 on the golden query set.
5. A reviewer can explain the architecture in 3 minutes from the README + docs.
