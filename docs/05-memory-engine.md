# 05 — Memory Engine

The four algorithms that carry the project: **ingest pipeline**, **conflict resolution**, **temporal model**, **retrieval**. Each is pure Python, unit-testable without network calls, and lives behind one interface.

---

## 1. Ingest pipeline (write path)

```
text + session context
        │
   ┌────▼─────────────────────────────────────────────┐
   │ 1. Preprocess                                    │
   │    trim, length check, hash, language check      │
   └────┬─────────────────────────────────────────────┘
        │
   ┌────▼─────────────────────────────────────────────┐
   │ 2. Extract (LLM, strict JSON, temperature 0)     │
   │    text → CandidateMemory[0..n]                  │
   │    - drop non-memorable chatter                  │
   │    - resolve pronouns against session context    │
   │    - separate multiple assertions per sentence   │
   └────┬─────────────────────────────────────────────┘
        │
   ┌────▼─────────────────────────────────────────────┐
   │ 3. Normalize                                     │
   │    predicate → registry key (alias table)         │
   │    object → canonical form (trim, case, units)    │
   │    entity tagging, scope inference               │
   │    temporal expression → valid_from (granularity) │
   └────┬─────────────────────────────────────────────┘
        │
   ┌────▼─────────────────────────────────────────────┐
   │ 4. Embed (one batched model call)                │
   │    embed("subject predicate object | content")   │
   └────┬─────────────────────────────────────────────┘
        │
   ┌────▼─────────────────────────────────────────────┐
   │ 5. Candidate retrieval per candidate             │
   │    a) exact key: same subject+predicate+scope    │
   │    b) vector top-k (k=5) among active +         │
   │       superseded (historical context)            │
   │    union, dedupe, cap 8 candidates               │
   └────┬─────────────────────────────────────────────┘
        │
   ┌────▼─────────────────────────────────────────────┐
   │ 6. Conflict detection  → Relation + score        │
   │ 7. Action decision     → Action + confidence     │
   │    (auto-apply if ≥ threshold, else review)      │
   └────┬─────────────────────────────────────────────┘
        │
   ┌────▼─────────────────────────────────────────────┐
   │ 8. Apply (Mongo transaction where supported)     │
   │    memory writes · version rows · relations ·    │
   │    conflict doc · audit entries                  │
   └────┬─────────────────────────────────────────────┘
        │
   ┌────▼─────────────────────────────────────────────┐
   │ 9. Respond with per-candidate outcomes           │
   └──────────────────────────────────────────────────┘
```

### 1.1 Extraction contract

The LLM must return exactly:

```json
{
  "memories": [
    {
      "content": "User lives in Berlin",
      "subject": "user",
      "predicate": "lives_in",
      "object": "Berlin",
      "object_type": "location",
      "memory_type": "fact",
      "scope": "personal",
      "polarity": "affirmed",
      "modality": "asserted",
      "confidence": 0.9,
      "source_span": "I moved to Berlin last month",
      "temporal": { "kind": "since", "value": "2025-09-01", "granularity": "month", "expression": "last month" },
      "entities": [{ "text": "Berlin", "type": "location" }]
    }
  ],
  "skipped_reason": null
}
```

Rules given to the model:
- One assertion per entry; split compound sentences.
- `subject` is `"user"` unless a third party is named (then their canonical name).
- Never invent; omit when unsure. Emotional filler → `skipped_reason`.
- Preferences with a comparator ("better than") keep their full object.
- Past-tense / "used to" → `temporal.kind = "ended"`; current state → omitted or `"kind": "since"`.
- Hedged statements ("I think", "maybe") → `modality: hedged`, confidence ≤ 0.5.
- Questions, instructions, hypotheticals are not memories.

Validation: Pydantic parse → on failure, one repair retry (feed the error back) → on second failure `EXTRACTION_FAILED`, nothing written. `extractor_version` is stored with every memory so prompt changes are auditable.

### 1.2 Normalization

- **Predicate registry** (`normalizer.py`) maps aliases to canonical keys: `lives in / based in / residing in → lives_in`; `works at / employed by → works_for`. ~40 predicates at launch: `lives_in, works_for, job_title, birthday, name, age, email, phone, has_pet, pet_name, likes, dislikes, allergic_to, speaks, studies_at, has_goal, relationship_status, partner_name, has_child, timezone, diet, hobby, skill, project, deadline, constraint, …`
- Unknown predicate → stored as-is, flagged `predicate_unregistered: true`, treated as `multi_valued` (conservative: it can never auto-supersede).
- Object canonicalization is predicate-aware: dates → ISO + granularity, numbers → unit-normalized string, booleans → `true/false`, entities → lowercase trimmed with original kept in `object_raw`.
- Dedupe key: `sha1(user_id|subject|predicate|scope.type|scope.ref|object_normalized|polarity)`.

### 1.3 Scope inference

Default `personal`. `work` when the statement mentions an employer/client/project; `health` for medical facts; `project` with `ref` when a named project is involved. Explicit user marker ("at work") wins. Scope is a **soft** signal: it never blocks a conflict from being recorded, it only changes the chosen action (REPLACE within scope, COEXIST across scopes).

### 1.4 Idempotency

`text_hash = sha256(text)`; `(session_id, message_id)` and `text_hash` are checked before the LLM call. Repeated ingest returns the stored `IngestResult` (`"cached": true`). This also protects against double-submit and retry storms.

---

## 2. Conflict detection and resolution

### 2.1 Predicate semantics (the deterministic backbone)

```python
@dataclass(frozen=True)
class PredicateSpec:
    key: str
    value_type: Literal["entity", "date", "number", "boolean", "text"]
    functional: bool      # one value can be true at a time
    multi_valued: bool    # many values can be true simultaneously
    scope_sensitive: bool # different scopes may hold different values
    aliases: tuple[str, ...]

lives_in  = PredicateSpec("lives_in",  "entity", functional=True,  multi_valued=False, scope_sensitive=True)
birthday  = PredicateSpec("birthday",  "date",   functional=True,  multi_valued=False, scope_sensitive=False)
likes     = PredicateSpec("likes",     "entity", functional=False, multi_valued=True,  scope_sensitive=True)
works_for = PredicateSpec("works_for", "entity", functional=True,  multi_valued=True,  scope_sensitive=True)
```

Two memories can only conflict if they share `(subject, predicate)` and their scopes overlap or the predicate is `scope_sensitive`. This alone removes most false positives and runs in microseconds.

### 2.2 Relation classification

For each `(candidate C, existing E)` pair from candidate retrieval:

```
P = registry[C.predicate]

1  if same_dedupe_key(C, E)                  → DUPLICATE      1.00
2  if P.multi_valued and C.object != E.object→ COEXIST        0.95
3  if C.polarity != E.polarity               → CONTRADICTION  0.92   (negation flip)
4  if C.object != E.object and P.functional:
     a  if scopes_disjoint(C, E)             → COEXIST        0.85
     b  if C.object is_refinement_of E.object→ REFINEMENT     0.78
     c  else                                  → CONTRADICTION  0.85 + 0.1*sim
5  if similarity ≥ 0.9 and same predicate     → DUPLICATE      0.90
6  else                                       → UNRELATED
```

`is_refinement_of` = token subset with equal-or-more specificity, or numeric/date value with finer granularity ("March" → "March 3"), or a longer phrase containing the shorter one as a qualifier ("coffee" → "flat white coffee"). Short objects (< 3 chars) never refine.

### 2.3 LLM adjudication (only when needed)

Invoked when the rule score is in the ambiguity band `[0.55, 0.80)`, when rule and vector signals disagree, or when `explicit_correction` cues are present without a rule match. Input: both memories, their scopes and timestamps, the raw source spans. Output, strict JSON:

```json
{ "relation": "contradiction", "preferred": "incoming",
  "rationale": "The user is correcting where they live; both refer to the same home base.",
  "confidence": 0.89 }
```

Guards: temperature 0, one repair retry, timeout 8 s, `llm_score` stored alongside `rule_score`; on failure the rule verdict is used with `detector: "rule"` and confidence capped at 0.7.

### 2.4 Action policy

Features extracted for the decision:

| Feature | Meaning |
| --- | --- |
| `scope_match` | same scope type/ref |
| `predicate_functional` | registry says one value at a time |
| `predicate_multi_valued` | registry says many values |
| `newer_assertion` | `C.recorded_at > E.recorded_at` |
| `explicit_correction` | cue words: "actually", "I meant", "not X, Y", "correction" |
| `explicit_supersession` | cue words: "moved", "no longer", "now", "switched", "changed" |
| `hedged` / `hypothetical` | candidate modality |
| `confidence_delta` | `C.confidence − E.confidence` |
| `temporal_kind` | `since` / `ended` / `unknown` |
| `similarity` | cosine(C, E) |

Policy (first matching row wins; deterministic order):

| # | Condition | Action |
| --- | --- | --- |
| 1 | relation = DUPLICATE | `NOOP` (not a conflict; count as dedupe) |
| 2 | relation = UNRELATED | `NOOP` (store as new memory) |
| 3 | `temporal_kind = ended` (past-tense statement) | `COEXIST` with `valid_to` set on the incoming memory — the old value keeps the later interval |
| 4 | `explicit_correction` and same scope | `MODIFY` |
| 5 | `last_wins_exception(...)` — candidate describes a *previous* period and is older than the existing value | `COEXIST` (backfill, non-overlapping intervals) |
| 6 | `explains_difference(...)` — different scope, or functional predicate with a scope discriminator, or multi-valued predicate | `COEXIST` |
| 7 | `trust_delta < 0` — hedged incoming, or `confidence_delta < −0.15`, or source reliability lower by ≥ 0.2, and no explicit correction | `REJECT` |
| 8 | `explicit_supersession` and `newer_assertion` and same scope | `REPLACE` |
| 9 | `newer_assertion` and same scope and `predicate_functional` | `REPLACE` |
| 10 | otherwise | `COEXIST` + `pending_review` |

**Decision confidence**

```
decision_conf = clamp(0.45*relation_score
                    + 0.20*semantic_similarity
                    + 0.15*max(C.confidence, 0.5)
                    + 0.10*(1 if newer_assertion else 0.5)
                    + 0.10*(1 if explicit_cue else 0.6), 0, 1)
```

`decision_conf ≥ settings.auto_apply_threshold` (default 0.75) → `status = auto_resolved`. Below → `pending_review`, and the applied effect is the **conservative** one: keep both memories active (incoming `status = "pending"`), never silently destroy data. The UI shows a review badge; the user resolves in one click.

### 2.5 Apply semantics

| Action | Writes |
| --- | --- |
| **REPLACE** | Incoming inserted `active`; for each conflicting memory: `status=superseded`, `is_current=false`, `valid_to = incoming.valid_from or incoming.created_at`, `superseded_by = incoming`. Incoming gets `supersedes=[…]`. Relation edges `supersedes` + `conflicts_with`. Version row on the outgoing memory (`REPLACE_OUT`) and the incoming (`REPLACE_IN`). `pending_review` memories that referenced the outgoing are marked `historical`. |
| **MODIFY** | No new memory. Existing memory's fields updated (`object`, `object_raw`, `content`, `confidence`, `source` appended to provenance trail, `version += 1`, `updated_at = now`). Embedding and `dedupe_key` recomputed. Incoming is not stored as a separate memory but is preserved in `memory_versions.change` and the conflict snapshot. `conflicts_with` edge links the two ids for the graph. |
| **COEXIST** | Incoming inserted `active` with its own scope (or interval). Existing stays `active` — or, for temporal backfill, both get non-overlapping `valid_from/valid_to`. `coexists_with` edge (undirected). Both appear in retrieval, disambiguated by scope and `as_of`. |
| **REJECT** | Incoming inserted with `status="rejected"`, `is_current=false`, `valid_from=valid_to=null`, plus `rejection_reason` in the conflict doc. Never returned by default retrieval or the graph; visible in the review UI and audit. `conflicts_with` edge retained for transparency. |

Every action is atomic: one Mongo transaction (Atlas replica sets support it) wrapping memory writes, version rows, relations, the conflict document and audit entries. If transactions are unavailable in the local dev DB, the service uses an ordered write with a compensating cleanup and logs `degraded_transaction: true`.

### 2.6 Worked example

```
E: lives_in = Bangalore   (active, personal, confidence .82, created 2024-02)
C: "I moved to Berlin last month."  → lives_in = Berlin, since 2025-09

rules:  same subject+predicate, functional, same scope, different object,
        similarity .71, cue "moved" → REPLACE (rule score .95)
policy: row 8 → REPLACE
apply:  E.valid_to = 2025-09-01, E.status = superseded, C.supersedes = [E]

"As of 2025-05" → Bangalore.   "As of today" → Berlin.
```

---

## 3. Temporal model

Two time axes, kept deliberately simple:

| Axis | Fields | Question answered |
| --- | --- | --- |
| **Valid time** (world) | `valid_from`, `valid_to` | When was the fact true? |
| **Transaction time** (system) | `created_at`, `updated_at`, `version`, `source.ingested_at` | When did we believe it, and since when? |

### 3.1 Interval rules

- `valid_from` comes from an explicit or resolved temporal expression; otherwise defaults to `source.ingested_at` with `date_granularity="instant"`.
- `valid_to = null` means "still true" for an `active` memory.
- On REPLACE: `old.valid_to = new.valid_from` (clamped to ≥ `old.valid_from`; if that would invert the interval, use `new.created_at`).
- On temporal backfill (statement about the past): the incoming memory is stored with `valid_from`/`valid_to` inside the historical window and status `historical` if it is not current, `active` otherwise.
- Past-tense statements ("I used to live in Delhi") never supersede a current value; they create history with a closed interval.

### 3.2 Relative-date resolution

`services/extraction/temporal.py` (regex-based, no heavy dependency):

| Expression | Resolution against `asserted_at` |
| --- | --- |
| "last month" | month start of previous month, granularity `month` |
| "since 2023" / "in 2023" | `2023-01-01`, granularity `year` |
| "two years ago" | `asserted_at - 2y`, granularity `year` |
| "yesterday" / "last week" | minus 1 day / ISO week start, granularity `day` |
| "now" / "currently" | `asserted_at`, granularity `instant` |

Unparseable expressions → no interval (`valid_from = ingested_at`), and the raw expression is kept in `qualifiers.time_expression` for the UI. LLM-supplied dates are validated: rejected if after `asserted_at + 1 day` or before 1900.

### 3.3 Point-in-time query

```python
def as_of_filter(t: datetime) -> dict:
    return {
        "valid_from": {"$lte": t},
        "$or": [{"valid_to": None}, {"valid_to": {"$gt": t}}],
        "status": {"$in": ["active", "superseded", "historical"]},
    }
```

`include_history=false` (default) additionally requires `status == "active"` for the *current* view. `as_of` ignores the status filter's current-ness and returns what was true at `t` — a superseded memory whose interval covers `t` is the correct answer.

Optional `known_at` (transaction time) answers "what did the system believe on date X" — implemented as `created_at <= known_at` and (`superseded_at` is null or `> known_at`). Phase 5 stretch; the fields exist from day one so no migration is needed.

### 3.4 Chain integrity

Supersession chains (`A → B → C`) must stay linear per `(subject, predicate, scope)`:

- On REPLACE, only memories whose `valid_to` is null (i.e. current) are superseded.
- A cycle check runs before commit: following `supersedes` links from `C` must never reach `C`.
- Repairs (manual override) append compensating versions; they never rewrite intervals retroactively without an audit event.

---

## 4. Retrieval

### 4.1 Stages

1. **Filter** — `user_id`, `status`, optional `as_of`, `scope`, `memory_type`, `subject`.
2. **Candidate generation** — Atlas `$vectorSearch` with `numCandidates = 8 * k`, plus a lexical pass (`content`/`object` substring or token overlap) unioned in for exact-name queries ("Acme").
3. **Relation expansion** (optional, `expand_relations=true`) — add 1-hop neighbours through `supersedes` / `coexists_with` so a current memory brings its history into context, bounded to `k` extra items.
4. **Re-rank**.
5. **Diversify** (MMR, λ = 0.7) to avoid five paraphrases of the same fact.
6. **Assemble context** within a token budget.

### 4.2 Score

```
sim_norm   = (cosine − min_similarity) / (1 − min_similarity)
recency    = exp(−ln2 · age_days / 90)              # 90-day half-life
scope_boost= 1.0 if request scope matches else 0.85
score = 0.55·sim_norm + 0.15·recency + 0.15·importance
      + 0.10·confidence + 0.05·scope_boost
```

Ties broken by `updated_at desc, _id asc` for determinism. `score_parts` is returned so the UI can explain ranking (a strong resume detail).

### 4.3 Context assembly

Ordered sections, hard token budget (~1 200 tokens, 4 chars/token estimate):

```
[current facts]        newest, highest score, grouped by predicate
[scope: work]          only when scope filter is set
[previously]           superseded facts with their intervals, max 3
[sources]              one line per cited memory id
```

Never include `rejected` memories. Never include more than one value per functional predicate in `[current facts]` — if two active values exist, show both and flag the unresolved conflict explicitly rather than picking silently.

### 4.4 `/ask` (stretch)

Reuses retrieval, adds a strict answer prompt: answer only from `[current facts]`, cite memory ids inline, answer "I don't have a stored memory for that" when the top score is below `min_answer_score` (0.45). This refusal behavior is the visible proof that retrieval is grounded.

---

## 5. Memory relationship graph

### 5.1 Edges

| Type | Created by | Direction | Meaning |
| --- | --- | --- | --- |
| `supersedes` | REPLACE | directed new → old | B replaced A |
| `conflicts_with` | any conflict | undirected | Recorded contradiction |
| `coexists_with` | COEXIST | undirected | Valid in different scopes/intervals |
| `same_topic` | ingest, top-3 neighbours ≥ 0.70, capped | undirected | Topical affinity |
| `derived_from` | future: summarization | directed | Memory derived from another |

`superseded_by` on the memory document is the backlink for fast lookups; `memory_relations` is the queryable tuple store.

### 5.2 Build

```python
def build_user_graph(user_id, *, focus=None, depth=1, types=None, max_nodes=250) -> GraphOut:
    mems = load_memories(user_id, include_history=False)   # active + superseded + historical
    edges = load_relations(user_id, types=types)
    G = nx.DiGraph()
    G.add_nodes_from(...); G.add_edges_from(...)
    if focus: G = nx.ego_graph(G, focus, radius=depth, undirected=True)
    if G.number_of_nodes() > max_nodes:
        G = highest_centrality_subgraph(G, max_nodes)      # deterministic truncation
    communities = nx.community.greedy_modularity_communities(G.to_undirected())
    ...
```

Graph state is **never persisted** — it is a projection rebuilt per request (cheap for ≤ 5 000 nodes, and avoids drift between documents and edges). `max_nodes` truncation is explicit in the response (`truncated: true`).

### 5.3 Analytics exposed

- `clusters`: community id + size + dominant predicate/topic, used for colors and the legend.
- `degree` / `betweenness_centrality`: "most connected belief" panel; bridges between topics are usually goals or constraints.
- **Supersession chains**: longest path in the `supersedes` subgraph → "how this belief evolved" strip in the UI.
- Orphan count and conflict density: dashboard health indicators.

### 5.4 UI mapping

Server nodes → React Flow `Node` (`id`, `data.label/predicate/object/status/confidence/cluster_id`), edges → `Edge` with `type` mapped to `smoothstep` and marker styles per edge type. Layout with dagre (top-down for supersession chains, force-directed for mixed graphs). Node interactions: click → side panel with provenance and history; double-click → focus subgraph (`focus=<id>` request).

---

## 6. Module interfaces (for testability)

```python
class FactExtractor(Protocol):
    async def extract(self, text: str, ctx: ExtractionContext) -> ExtractionResult: ...

class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...

class VectorSearch(Protocol):
    async def neighbours(self, user_id: str, vector: list[float], *, k: int, filters: dict) -> list[MemoryHit]: ...

class ConflictDetector(Protocol):
    def classify(self, candidate: CandidateMemory, existing: Memory) -> RelationVerdict: ...

class ActionPolicy(Protocol):
    def choose(self, verdict: RelationVerdict, ctx: DecisionContext) -> ConflictDecision: ...

class Answerer(Protocol):          # stretch
    async def answer(self, question: str, context: str) -> AnswerResult: ...
```

Every algorithm above is a pure function of its inputs plus the predicate registry and settings. Tests inject fakes for LLM and embeddings; the conflict suite is deterministic and runs without network in milliseconds.
