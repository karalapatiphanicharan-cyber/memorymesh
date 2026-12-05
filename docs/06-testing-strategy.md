# 06 — Testing Strategy

Goal: the *decisions* are correct and reproducible, not that every pixel exists. Tests are organized around the algorithms, because that is where the project's value and bug risk are.

---

## 1. Pyramid

| Layer | Tool | Count target | Runtime budget |
| --- | --- | --- | --- |
| Unit (pure logic) | pytest | 60–80 | < 5 s |
| Integration (API + Mongo) | pytest + httpx AsyncClient + test DB | 15–20 | < 60 s |
| Golden / evaluation | pytest + JSON fixtures | 4 suites | < 90 s |
| Frontend unit | Vitest + React Testing Library | 8–12 | < 10 s |
| E2E smoke | Playwright (optional) | 1–2 | < 60 s |

No test calls a real LLM. `FakeExtractor`, `FakeEmbedder` (deterministic hash → vector) and `FakeAdjudicator` are injected via FastAPI dependency overrides.

---

## 2. Unit suites

### 2.1 Conflict detection (`tests/unit/test_detector.py`)
Enumerate the relation matrix per predicate type:

- functional + same scope + different object → CONTRADICTION
- functional + disjoint scope + `scope_sensitive` → COEXIST
- multi-valued + different object → COEXIST
- polarity flip → CONTRADICTION (score ≥ 0.9)
- date refinement ("March" → "March 3") → REFINEMENT
- exact duplicate (object case/whitespace variants) → DUPLICATE
- unregistered predicate + different object → never CONTRADICTION
- unrelated predicates → UNRELATED

### 2.2 Action policy (`tests/unit/test_policy.py`)
One test per policy row, plus:
- `REJECT` when incoming is hedged and confidence delta < −0.15
- `COEXIST` + `pending_review` for the ambiguous fallback
- determinism: 100 shuffled orderings of the same inputs produce the same action
- threshold boundary: `decision_conf == threshold` auto-applies (documented `>=`)

### 2.3 Temporal (`tests/unit/test_temporal.py`)
- relative expressions table: "last month", "since 2023", "two years ago", "yesterday", "currently" against a fixed `asserted_at`
- `valid_to` clamping when REPLACE receives an earlier `valid_from` than the old one
- `as_of` filter predicate includes/excludes boundary timestamps (`valid_to == t` → excluded, half-open interval)
- backfill: past-tense statement does not supersede current
- cycle guard raises on `A→B→A`

### 2.4 Ranking (`tests/unit/test_ranker.py`)
- monotonicity: higher similarity never lowers the score, all else equal
- recency decay halves at 90 days
- scope mismatch penalty applies
- stable tie-break order
- MMR diversity: 3 paraphrases of one fact do not occupy all top-3 slots

### 2.5 Normalization (`tests/unit/test_normalizer.py`)
- alias → canonical predicate mapping
- object canonicalization per value type (dates, numbers, booleans)
- `dedupe_key` stability across case/whitespace/unicode normalization
- entity extraction fallback when the LLM returns none

---

## 3. Integration suites

Use a dedicated `memorymesh_test` database (Atlas free tier or local Mongo). Fixtures truncate collections between tests; `pytest-asyncio` with session-scoped client.

| Test | Asserts |
| --- | --- |
| `test_ingest_replace.py` | Two turns (Bangalore → Berlin): old superseded, interval closed, one conflict `REPLACE`, 2 version rows, 2+ audit rows |
| `test_ingest_modify.py` | Birthday correction: same memory id, `version == 2`, no duplicate memory, object changed |
| `test_ingest_coexist.py` | Work vs home city: both active, distinct scopes, `coexists_with` edge |
| `test_ingest_reject.py` | Hedged contradictory statement: `status == "rejected"`, absent from `/search` and `/graph` |
| `test_dedupe.py` | Same text twice → second returns `cached`, memory count unchanged |
| `test_search_as_of.py` | Historical query returns Bangalore, current returns Berlin |
| `test_conflict_override.py` | Resolve `pending_review` as COEXIST → statuses, scopes, audit event |
| `test_graph_projection.py` | Nodes/edges match stored relations; `max_nodes` truncation flagged |
| `test_errors.py` | 404/409/422 envelopes; oversized text rejected before the LLM call |
| `test_user_scoping.py` | A memory created for user A is invisible to user B (repository-level filter) |

Integration tests assert on **documents and API payloads**, never on internal call counts.

---

## 4. Golden datasets (the real evaluation)

`tests/fixtures/scenarios/` — each JSON file:

```json
{
  "name": "relocation",
  "turns": [
    { "text": "I live in Bangalore.", "asserted_at": "2024-02-01T00:00:00Z" },
    { "text": "I moved to Berlin last month.", "asserted_at": "2025-10-04T09:12:00Z" }
  ],
  "expected": {
    "final_state": [{ "predicate": "lives_in", "object": "Berlin", "status": "active" }],
    "actions": ["REPLACE"],
    "history_contains": [{ "predicate": "lives_in", "object": "Bangalore" }],
    "as_of": [{ "at": "2025-05-01T00:00:00Z", "expect_object": "Bangalore" }]
  }
}
```

Required scenarios (12 minimum):

1. relocation (REPLACE)
2. birthday correction (MODIFY)
3. work vs home city (COEXIST)
4. hedged hallucination (REJECT)
5. duplicate restatement (NOOP/dedupe)
6. preference accumulation ("likes coffee", "likes tea" → both)
7. negation flip ("I don't eat meat" after "I eat meat")
8. past-tense history ("used to live in Delhi")
9. employer change with project scope
10. out-of-order backfill (older fact ingested later)
11. multi-fact turn (two independent memories from one sentence)
12. pronoun resolution across turns ("My sister Maya… she lives in Lisbon")

The extractor and adjudicator are faked for CI determinism; a separate **live** suite (`pytest -m live`, excluded by default, requires `LLM_API_KEY`) runs the real model to measure prompt quality drift. It is not part of the pass/fail gate but is run before each demo.

---

## 5. Metrics

| Metric | Definition | Target |
| --- | --- | --- |
| Extraction precision | correct memories / extracted memories | ≥ 0.85 |
| Extraction recall | correct memories / labelled facts | ≥ 0.80 |
| Conflict precision | true conflicts / flagged conflicts | ≥ 0.85 |
| Conflict recall | true conflicts / all true conflicts | ≥ 0.80 |
| Action accuracy | chosen action matches label | ≥ 0.85 |
| Retrieval hit@5 | query with a correct memory in top 5 | ≥ 0.85 |
| `as_of` accuracy | correct historical value returned | 1.00 on golden set |
| p95 retrieval latency | measured in integration tests | ≤ 800 ms |

`scripts/eval.py` prints a table from the golden fixtures; results are pasted into the README as evidence. This is the honest-performance section a reviewer looks for.

---

## 6. Frontend testing

- **Vitest + RTL**: `StatusBadge`/`ActionBadge` map every enum value; `ConfidenceMeter` renders the correct numeric label; `MemoryRow` shows superseded state; `formatRelativeTime` handles UTC.
- **Graph**: transform function (server payload → React Flow nodes/edges) is pure and unit-tested; the canvas itself is not.
- **Playwright (optional)**: load dashboard → open memories → click a memory → history timeline renders. One test, no more.
- **Manual checklist** for the demo: four actions visible, `as_of` toggle changes the value, graph filters work, 390 px layout does not overflow.

---

## 7. Quality gates

```bash
# backend
ruff check app tests
pytest -q                      # unit + integration + golden
pytest -q -m live              # manual, needs LLM key

# frontend
npm run typecheck              # tsc --noEmit
npm run lint
npm run test -- --run
npm run build
```

CI (GitHub Actions, single workflow): backend lint + pytest (Mongo via service container), frontend typecheck + build. Secrets never required for CI — fakes only.

Definition of done for a phase: its listed tests exist and pass, and no unrelated test regressed.
