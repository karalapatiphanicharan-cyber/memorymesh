# Phase 5 — Conflict Detection, Temporal Reasoning and Resolution

MemoryMesh now compares an extracted candidate with existing memories and
proposes one of four deterministic operations:

| Decision | Meaning |
| --- | --- |
| **REPLACE** | The new fact explicitly supersedes an old current value. |
| **MODIFY** | The new fact enriches an existing value. |
| **COEXIST** | Both facts are independently valid (different context, interval or multi-valued attribute). |
| **REJECT** | The candidate is a duplicate with no new information (or invalid/malformed). |

`NEEDS_REVIEW` is a **review status**, not a fifth decision. Analysis is separate
from execution; no API call changes a memory until an explicit resolve or
confirm call.

---

## 1. Architecture

```
candidate (Phase 4, pending review)
          │
          ▼
  memory_matcher ──────────────► related memories + match reasons
          │
          ▼
  conflict_detector ◄── temporal_reasoner
          │                    (validity windows, cues)
          ▼
  decision_engine ─────────────► REPLACE | MODIFY | COEXIST | REJECT
          │                         + confidence + requires_review
          ▼
  explanation_generator / ambiguity_handler
          │
          ▼
  analysis stored on the candidate (no memory writes)
          │
   reviewer confirms / changes / clarifies / rejects
          │
          ▼
  resolution_engine
     ├─ new memory + source provenance
     ├─ old interval closed (REPLACE)
     ├─ history snapshot + audit event
     ├─ SUPERSEDES / RELATED_TO relationship
     └─ conflict record with decision and explanation
```

Analysis endpoint → review panel → resolve endpoint. Candidate status becomes
`approved`/`rejected` only in the resolution step. Duplicate processing is
prevented by an atomic candidate claim.

---

## 2. Memory matching

`backend/app/reasoning/memory_matcher.py`

Only memories with the **same subject** are considered. Archived memories and
the candidate's own linked memory are excluded. Attribute comparison uses the
Phase 4 canonical attribute (so `programming_language` and `Programming
Language` match). Category alone is never enough.

Scoring inputs:

- subject match (required),
- normalised attribute match (`exact`, token overlap, or highly similar value),
- value similarity (token Jaccard),
- category match,
- context compatibility (the Phase 4 `— Source (...)` note is removed before
  comparing context tags).

Matches below `0.45` are discarded; results are sorted by score and capped by
`REASONING_MAX_MATCHES` (default 8). Each match carries reasons such as
`same normalized attribute`, `overlapping value tokens`, `different context` and
`multi-valued attribute`.

---

## 3. Conflict detection

`backend/app/reasoning/conflict_detector.py`

| Detection | Evidence |
| --- | --- |
| `duplicate` | same normalised subject, attribute and value, same context/interval |
| `negation` | stop/negation language in the source; previous value named |
| `supersede` | move/switch/change/`currently` language on a functional attribute |
| `refinement` | old value tokens are a subset of the new value plus detail |
| `temporal_difference` | validity windows do not overlap |
| `context_difference` | context tags are incompatible |
| `additional` | multi-valued attribute can hold both values |
| `contradiction` | same functional attribute, different value, no explicit change |

A mere `started learning Java` does **not** close an existing Python skill. For a
multi-valued attribute the source must name the old value with a stop/change cue
(`I stopped learning Python and started Java`). This protects legitimate
multiple skills.

---

## 4. Temporal reasoning

`backend/app/reasoning/temporal_reasoner.py`

Two axes are kept distinct:

- **valid time** — `valid_from` / `valid_to` in the world;
- **transaction time** — `created_at` / `updated_at` in MemoryMesh.

Rules:

- UTC everywhere; no local timestamps.
- Explicit dates/year/month bounds come from the Phase 4 date extractor.
- Month-only or relative wording keeps `temporal_expression` and leaves dates
  empty (`last month`, `since January` without a year).
- A completed past interval produces a **backfill** (`COEXIST`), never a
  replacement of a current fact.
- An explicit start date produces a **transition** and closes the old interval
  at that date (clamped to receipt time).
- Explicit stop/change/move language without a date closes at receipt time.
- Unknown temporal information leaves `old_valid_to` empty and raises review.
- A newer record alone never makes an old record historical.

---

## 5. Decision policy

`backend/app/reasoning/decision_engine.py`

Order of precedence (first applicable):

1. no match → `COEXIST` (new independent memory), confidence 0.90;
2. duplicate → `REJECT`, confidence ≈0.95;
3. explicit change → `REPLACE` (review if the transition has no temporal support
   or multiple memories match);
4. refinement → `MODIFY` (only while the existing memory is current);
5. temporal difference / context difference / multi-valued addition →
   `COEXIST`;
6. functional contradiction without explicit change → `COEXIST` with
   `requires_review=true` (conservative: both values retained);
7. otherwise `COEXIST` with review.

Decision confidence combines the detection score with the candidate's extraction
confidence (`min(detection_score, 0.6 + 0.4 × source_confidence)`). It is an
evidence score, never a calibrated probability. Thresholds:

| Setting | Default | Effect |
| --- | --- | --- |
| `REASONING_AUTO_RESOLVE_THRESHOLD` | 0.85 | at/above this, no extra review badge |
| `REASONING_REVIEW_THRESHOLD` | 0.65 | below this, always needs review |
| `REASONING_MAX_MATCHES` | 8 | match cap |

Nothing is applied automatically: even a high-confidence analysis waits for
`resolve`/`confirm`. This is deliberate for a single-user demo where memory
rewrites are costly.

---

## 6. Ambiguity and clarification

`backend/app/reasoning/ambiguity_handler.py` adds reviewer questions for:

- multiple functional matches (“which record should this update?”),
- a place statement naming two locations (“separate residences or a move?”),
- a `REPLACE` with no date (“when did it change?”),
- a contradiction without change language (“do both coexist?”),
- incompatible contexts.

`POST /api/reasoning/{candidate_id}/clarify` appends the clarification to the
candidate context, extracts a date if one is present and re-runs analysis. The
clarification is preserved on the candidate for audit.

---

## 7. Resolution

`backend/app/reasoning/resolution_engine.py`

### REPLACE

1. Re-check that the matched memory is still current.
2. Create the new memory with source provenance.
3. Close the old interval at the temporal boundary (or receipt time).
4. Mark the old memory `historical`; it remains fully readable.
5. Insert `SUPERSEDES` (new → old), history `REPLACED` and audit `REPLACED`.
6. Insert a resolved conflict record and a `CONFLICT_RESOLVED` event.
7. Mark the candidate approved with `memory_id`, decision, confidence and
   `resolved_at`.

### MODIFY

1. Preserve the old document in history.
2. Update the existing memory value/context/confidence in place.
3. Add a second source row linked to the same memory; both sources survive.
4. Record `UPDATED` history and event; no duplicate memory is created.

### COEXIST

1. Create the new memory.
2. Keep the existing memory untouched.
3. Add `RELATED_TO` for matched memories.
4. Record a resolved conflict/event when the relation was a contradiction or
   context/time difference.

### REJECT

1. Mark the candidate `rejected` with the decision explanation as
   `rejection_reason`.
2. Do not create a memory.
3. Retain the candidate, its source text and analysis for audit.

### Safety

- Atlas replica sets use a multi-document transaction.
- Standalone/local MongoDB falls back to ordered writes with a compensating
  rollback: newly created memory/history/event/source/relation/conflict rows are
  removed and updated memories/candidates are restored.
- An atomic candidate claim (`resolution_status=applying`) prevents two
  reviewers from resolving the same candidate twice.
- Creating a new memory through `REPLACE`/`COEXIST` never deletes old records.

---

## 8. Database changes

`memory_candidates` gained optional Phase 5 fields:

```
decision_type, decision_explanation, decision_confidence,
requires_review, review_status, resolution_status,
resolved_at, analysis_at, matched_memory_ids, affected_memory_ids,
matched_memories, reasoning_factors, temporal_analysis,
review_questions, clarification
```

`memory_conflicts` gained:

```
decision_type, decision_explanation, decision_confidence,
requires_review, resolution_status
```

`conflict_type` also accepts `additional`, `context_difference` and
`temporal_difference`. No existing field was removed, and old conflicts/candidates
remain readable through defaults. Indexes were added for candidate review status,
resolution status and decision type.

---

## 9. API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/reasoning/analyze/{candidate_id}` | Match/classify; optionally apply review edits |
| GET | `/api/reasoning/{candidate_id}` | Stored analysis |
| GET | `/api/reasoning/review` | Cases with `requires_review=true` |
| POST | `/api/reasoning/resolve/{candidate_id}` | Execute an eligible decision |
| POST | `/api/reasoning/{candidate_id}/confirm` | Confirm the proposed/changed decision |
| POST | `/api/reasoning/{candidate_id}/clarify` | Store clarification and re-analyse |
| GET | `/api/conflicts` | Existing conflict records, including resolved reasoning conflicts |
| GET | `/api/conflicts/stats` | Conflict counts |

Example:

```bash
curl -X POST http://localhost:8000/api/reasoning/analyze/CAND-1234ABCD
```

```json
{
  "candidate_id": "CAND-1234ABCD",
  "decision": "REPLACE",
  "confidence": 0.92,
  "requires_review": false,
  "review_status": "auto_ready",
  "explanation": "“Hyderabad” and “Berlin” describe the same location ...",
  "conflict_type": "supersede",
  "matched_memories": [{"memory_id": "mem_...", "value": "Hyderabad", "status": "current"}],
  "temporal": {"relation": "transition", "old_valid_to": "...", "new_valid_from": "..."},
  "review_questions": []
}
```

Resolution:

```bash
curl -X POST http://localhost:8000/api/reasoning/resolve/CAND-1234ABCD \
  -H 'Content-Type: application/json' \
  -d '{"note": "Confirmed move"}'
```

If `requires_review=true`, `resolve` without a decision returns
`409 REVIEW_REQUIRED`; `confirm` or `resolve` with an explicit decision proceeds.
Errors use `CANDIDATE_NOT_FOUND`, `REASONING_NOT_FOUND`,
`REASONING_STATE_INVALID`, `REVIEW_REQUIRED`, `REASONING_IN_PROGRESS`,
`MATCHED_MEMORY_NOT_FOUND` and `MEMORY_NOT_CURRENT`.

---

## 10. Frontend

- Candidate card action **Review conflicts** calls analysis.
- `ReasoningDecisionPanel` shows the candidate, matched memories, decision,
  confidence, explanation, temporal evidence, affected IDs and review questions.
- Actions: Confirm proposed, change decision + apply, clarify & re-analyse, or
  reject.
- Nothing is shown as applied before the API confirms; on success the shared
  workspace snapshot refreshes Explorer, timeline, graph and dashboard.
- Resolved reasoning conflicts also appear on the Conflicts page with their
  resolution and explanation.

---

## 11. Test coverage

Six focused modules, 43 Phase 5 tests:

- `test_memory_matcher.py` — attribute/subject/context matching, unrelated
  category rejection, self/archive exclusion, ordering.
- `test_conflict_detector.py` — contradiction, duplicate, refinement, explicit
  move, negation, multi-valued addition.
- `test_temporal_reasoner.py` — receipt-time transition, explicit start date,
  backfill, disjoint windows, unknown dates, month-only expressions.
- `test_decision_engine.py` — all four decisions, context coexistence, low
  confidence review, configurable thresholds.
- `test_ambiguity_handler.py` — two residences, preference contradiction,
  multiple matches, no unnecessary questions.
- `test_resolution_engine.py` — REPLACE/MODIFY/COEXIST/REJECT through the API,
  history, provenance, relations, events, conflict records, duplicate resolution
  prevention, needs-review confirmation, temporal boundary, clarification,
  invalid candidate validation, compensating rollback.

Run:

```bash
cd backend
python -m pytest -q
```

The whole suite passes without a running LLM or Atlas cluster (`mongomock`).

---

## 12. Known limitations

- Matching is lexical/structured, not semantic embedding search (later phase).
- Relative expressions such as “last month” keep their wording unless a year is
  explicit.
- An explicit change without a date closes the previous interval at receipt time.
- Contradictions without change language are conservative COEXIST cases marked
  for review, never silently replaced.
- MODIFY only updates a current memory; historical records are never rewritten.
- The resolution transaction depends on the MongoDB deployment supporting
  transactions; standalone deployments use compensating rollback.
- Only one primary match is updated by REPLACE. Multiple matches force review.
- There is no re-open endpoint; resolved candidates are terminal.
- No LLM adjudication is used; all decisions are deterministic and explainable.
