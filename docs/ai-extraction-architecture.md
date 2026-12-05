# Phase 4 — AI Memory Extraction

MemoryMesh turns a natural-language message into structured memory **candidates**
and lets a human decide which ones become memories. Extraction never writes a
memory, never resolves a contradiction, and never stores a value that is not
supported by the source text.

- Backend: `backend/app/extraction/`
- API: `POST /api/extraction/extract`, `/preview`, `/process`, `GET /status`
- Review: `GET /api/candidates`, `POST /api/candidates/{id}/approve|reject`
- UI: the **AI Memory Chat** page

This phase stops at candidate storage and human approval. Contradiction
resolution, embeddings and semantic retrieval are Phase 5.

---

## 1. Pipeline

```
natural-language message
        │
        ▼
 preprocess (trim, split sentences)  ── retention of the original sentence
        │
        ├─ provider = ollama ──► Ollama /api/generate (JSON mode)
        │                            │ parse → validate → drop unsupported
        │                            └─ failure → fallback
        │
        └─ provider = auto/rules ──► deterministic RuleExtractor
        │
        ▼
 normalize  (whitespace, articles, attribute aliases, value casing)
        │
        ▼
 categorize (attribute map → value keywords → model hint → Other)
        │
        ▼
 temporal   (explicit dates/years only; wording preserved)
        │
        ▼
 validate   (required fields, lengths, enums, confidence, interval)
        │
        ▼
 ground     (value must appear in the source; model hallucinations dropped)
        │
        ▼
 candidate  (pending_review, confidence heuristic, extraction_method)
        │
        ├─ /extract, /preview → returned only
        └─ /process           → memory_candidates collection
                                    │
                          reviewer approves / rejects
                                    │
                     memory + history + audit event + source provenance
```

The assistant reply in the UI is generated from this response. It never invents
facts or claims a memory was saved before the API confirms it.

---

## 2. Provider configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `EXTRACTION_PROVIDER` | `auto` | `auto`, `ollama` or `rules` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | local Ollama server |
| `OLLAMA_MODEL` | `llama3.2:3b` | must match an installed model |
| `OLLAMA_TIMEOUT_SECONDS` | `30` | request timeout |
| `EXTRACTION_FALLBACK_ENABLED` | `true` | allow rule fallback |
| `EXTRACTION_MAX_CANDIDATES` | `20` | cap per message |

Provider behaviour:

- **auto** — use Ollama only when the server is reachable **and** the configured
  model is installed; otherwise run the rule extractor and report the fallback.
- **ollama** — prefer the model; on timeout, HTTP error, missing model, invalid
  JSON or a rejected response, fall back when enabled, or return `503
  EXTRACTION_UNAVAILABLE` when fallback is disabled.
- **rules** — never contact a model. Used by the test suite and offline demos.

`GET /api/extraction/status` reports the configured provider, the active
extractor, the model name, Ollama reachability, whether the model is installed,
the fallback flag, the models the server lists, and a human-readable message.
The status check is cached for five seconds.

### Local model setup (Ollama)

Ollama is optional. Without it, MemoryMesh still extracts the supported patterns
with transparent rules; free-form sentences are handled less completely and the
API says so in `warnings`.

1. Install Ollama from <https://ollama.com/download> (Windows installer, macOS
   app, or `curl -fsSL https://ollama.com/install.sh | sh` on Linux).
2. Confirm the server is running: `ollama --version` and
   `curl http://localhost:11434/api/tags`.
3. Pull a small instruction-following model. 3B models are enough for this
   schema and run on a laptop:
   ```bash
   ollama pull llama3.2:3b
   # alternatives: qwen2.5:3b, phi3:mini, mistral:7b (more RAM)
   ```
4. Set the model name in `backend/.env`:
   ```
   EXTRACTION_PROVIDER=auto
   OLLAMA_BASE_URL=http://localhost:11434
   OLLAMA_MODEL=llama3.2:3b
   ```
5. Restart the API and check `GET /api/extraction/status`. The response should
   show `"ollama_available": true` and `"model_available": true`.
6. Send a message in the chat page. The preview badge should read **local
   model**.

The application never downloads a model automatically and never assumes one is
installed. Model installation is an explicit operator step.

---

## 3. Candidate schema

`memory_candidates` documents and API responses use:

```json
{
  "candidate_id": "CAND-1E2C8AF5",
  "subject": "User",
  "attribute": "Programming Language",
  "value": "Python",
  "category": "Skills",
  "context": "technical skills",
  "source_text": "I know Python and Java.",
  "source_type": "user_input",
  "confidence": 0.9,
  "extraction_method": "rules",
  "temporal": {
    "valid_from": null,
    "valid_to": null,
    "temporal_expression": null
  },
  "status": "pending_review",
  "created_at": "2026-12-01T13:11:46Z",
  "reviewed_at": null,
  "memory_id": null,
  "rejection_reason": null
}
```

- `candidate_id` is generated (`CAND-` + 8 hex characters) and unique.
- `source_text` is the original sentence, retained verbatim.
- `status` is `pending_review`, `approved` or `rejected`.
- `memory_id` links an approved candidate to its memory.
- `created_at` is the extraction time; `valid_from`/`valid_to` describe when the
  fact is true, not when it was received.

Indexes: unique `candidate_id`, `(status, created_at)` for the review queue,
`category`, and `memory_id`.

---

## 4. Categories

Ten categories are shared by the backend enum and the frontend union:

| Category | Typical attributes |
| --- | --- |
| Education | Education, Institution |
| Skills | Programming Language, Learning Framework, Skill |
| Work | Employer, Job Title |
| Projects | Current Project, Project |
| Preferences | Preference, UI Preference |
| Personal | Name, Age, Location |
| Goals | Career Goal, Goal |
| Interests | Interest |
| Technology | Technology, tools/platforms |
| Other | anything that cannot be classified confidently |

`categorizer.py` resolves, in order: canonical attribute map → value keywords →
validated model hint → `Other`. A model's category suggestion cannot override a
strong attribute mapping, and unknown facts are **not** guessed into a category.

---

## 5. Attributes and values

- Attribute synonyms are canonicalized: `programming_language` → `Programming
  Language`, `company` → `Employer`, `theme preference` → `UI Preference`.
- Unknown attributes are title-cased, not dropped.
- Values keep their wording; leading articles and trailing punctuation are
  removed, and an ordinary lowercase value is capitalized (`dark themes` →
  `Dark themes`). `iPhone` and `eBay` keep their casing.
- List values (`Python and Java`) are split into separate candidates.
- Subject is `User` for first-person statements.

---

## 6. Temporal information

Temporal information is resolved conservatively:

| Expression | `valid_from` | `valid_to` | `temporal_expression` |
| --- | --- | --- | --- |
| `currently`, `now` | extraction time | — | `currently` |
| `previously`, `used to`, `no longer` | — | extraction time | expression |
| `last month`, `recently`, `started learning` | — | — | expression |
| `since January` (no year) | — | — | expression |
| `since January 2024` | 2024-01-01 | — | expression |
| `until March 2026` | — | 2026-03-31 23:59:59Z | expression |
| `from 2024 to 2026` | 2024-01-01 | 2026-12-31 23:59:59Z | expression |
| `in September` (no year) | — | — | expression |
| `in September 2025` | 2025-09-01 | — | expression |
| `2024-03-15` | that date | — | expression |

Explicit years resolve to year boundaries and month+year to month boundaries;
that is documented rather than presented as an exact date. Anything uncertain
keeps its wording and leaves timestamps empty. `valid_to < valid_from` is
rejected by validation. Temporal conflict handling belongs to Phase 5.

---

## 7. Deterministic rule extractor

`rule_extractor.py` covers first-person patterns only. It is transparent code,
not a general parser.

| Fact | Example pattern | Attribute / category |
| --- | --- | --- |
| Education | "I am studying B.Tech Computer Science", "I am a CSE student" | Education / Education |
| Skills | "I know Python and Java", "I started learning React last month" | Programming Language or Learning Framework / Skills |
| Work | "I work at Google" | Employer / Work |
| Location | "I live in Berlin", "I moved to Berlin in September" | Location / Personal |
| Preferences | "I prefer dark themes" | UI Preference / Preferences |
| Interests | "I am interested in machine learning" | Interest / Interests |
| Goals | "My goal is to become an AI engineer" | Career Goal / Goals |
| Projects | "I am currently building an AI chatbot" | Current Project / Projects |
| Tools | "I use Docker" | Technology / Technology |
| Personal | "My name is Alex", "I am 25 years old" | Name or Age / Personal |

Negated statements ("I stopped learning Python") are skipped; a following
positive clause ("now focus only on Java") can still produce a candidate.
Sentences outside these patterns return no candidates and the response asks for
a clearer statement. Values are taken from the matched sentence, so the rules
cannot invent a fact.

---

## 8. Local LLM extraction

`llm_extractor.py` calls Ollama `POST /api/generate` with:

- `format: "json"`, `temperature: 0`, `num_predict: 900`;
- a prompt that lists the schema, forbids invented facts, forbids date guessing,
  forbids contradiction resolution, and wraps the user text in `<message>` tags
  as data rather than instructions.

The response must be `{"facts": [ ... ]}`. The parser tolerates markdown fences
and extracts the first JSON object. Every fact then goes through:

1. attribute/value non-empty;
2. normalization and canonical attributes;
3. **grounding check** — the value must appear in the original message, either
   as a compact substring or by all its tokens; otherwise the fact is dropped;
4. sentence selection for `source_text`;
5. temporal extraction from the sentence;
6. category resolution;
7. full validation.

If the model returns invalid JSON, an empty response, a non-list `facts`, or
facts that all fail validation, extraction raises a provider error and the engine
uses the rule fallback (when enabled), recording the reason in `warnings`.

**Confidence** is never taken from the model. `confidence.py` assigns documented
heuristics: explicit rule 0.92, listed item 0.90, LLM fact grounded in its
sentence 0.85, partial support 0.65, ambiguous 0.50. These are labels of evidence
strength, not calibrated probabilities.

```
invalid JSON / timeout / missing model → fallback (if enabled)
valid JSON, 0 facts                   → success with candidate_count 0
valid JSON, some invalid facts        → valid facts kept, invalid dropped
value not present in the message      → dropped, never stored
```

---

## 9. Validation rules

`validator.py` rejects a candidate when:

- subject, attribute or value is empty;
- `source_text` is missing;
- subject/attribute exceed 120 characters, value 2000, source text 1000;
- confidence is not a number in `[0, 1]`;
- `valid_to` precedes `valid_from` or a temporal field is not a datetime;
- the category is unknown (it becomes `Other` only when the attribute/value
  cannot be classified; an invalid explicit category is an error).

Approval re-validates the merged candidate, so reviewer edits cannot bypass
these rules.

---

## 10. Candidate lifecycle

```
message ─► extract ─► validate ─► pending_review ─┬─ approve ─► memory
                                                   └─ reject  ─► rejected (audit)
```

**Approval**

- Allowed only from `pending_review`; commission is atomic with
  `find_one_and_update`, so two concurrent approvals cannot both create memories.
- Reviewer edits (subject, attribute, value, category, context, confidence,
  temporal) are applied and stored on the candidate.
- A memory is created through the Phase 3 `MemoryService`:
  - `source = "Conversation"`, `status = current` (or `historical` when a
    complete interval ends in the past);
  - context includes the original sentence;
  - a `memory_sources` row records `source_type = extraction_candidate`,
    `candidate_id`, `source_text` and the created `memory_id`;
  - the memory gets its usual `CREATED` history snapshot and audit event; the
    event explanation names the candidate.
- The candidate is marked `approved`, `reviewed_at` is set, `memory_id` is
  linked.
- A second approval returns `409 CANDIDATE_ALREADY_REVIEWED`.

**Rejection**

- Allowed only from `pending_review`.
- Sets `rejected`, `reviewed_at`, optional `rejection_reason`.
- The candidate is kept; no memory, event or history is created.
- Approval of a rejected candidate returns `409`.

No conflict is created or resolved during approval. If a new fact contradicts an
existing memory, both remain as they are until Phase 5.

---

## 11. API

Base: `http://localhost:8000/api`. Full reference:
[`api-documentation.md`](api-documentation.md).

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/extraction/extract` | extract candidates, do not save |
| POST | `/extraction/preview` | same, explicit preview semantics |
| POST | `/extraction/process` | extract + persist `pending_review` candidates |
| GET | `/extraction/status` | provider/model/fallback availability |
| GET | `/candidates?status=&category=&page=&limit=` | review queue |
| GET | `/candidates/{candidate_id}` | one candidate |
| POST | `/candidates/{candidate_id}/approve` | create memory from candidate |
| POST | `/candidates/{candidate_id}/reject` | reject, keep for audit |

Example:

```bash
curl -X POST http://localhost:8000/api/extraction/process \
  -H 'Content-Type: application/json' \
  -d '{"text":"I know Python and Java.","source_type":"user_input"}'
```

```json
{
  "success": true,
  "extraction_method": "rules",
  "provider": "auto",
  "model": null,
  "fallback_used": true,
  "candidate_count": 2,
  "candidates": [{"candidate_id": "CAND-…", "status": "pending_review", "…": "…"}],
  "warnings": ["Ollama is not reachable at http://localhost:11434.", "Used the deterministic rule fallback instead."],
  "insufficient": false,
  "message": null
}
```

Approval body is optional; fields omitted keep the candidate values:

```json
{ "value": "Python 3.13", "confidence": 0.95 }
```

Errors use the shared envelope (`CANDIDATE_NOT_FOUND`, 404;
`CANDIDATE_ALREADY_REVIEWED`, 409; `VALIDATION_ERROR`, 400/422;
`EXTRACTION_UNAVAILABLE`, 503).

---

## 12. Frontend integration

Files: `types/candidate.ts`, `services/extractionService.ts`,
`hooks/useExtraction.ts`, `components/chat/MemoryCandidateCard.tsx`,
`components/chat/ExtractionPreview.tsx`.

The chat page calls `/api/extraction/process`, so every shown candidate already
exists as `pending_review` and can be approved or rejected. It renders:

- processing state while extracting and validating;
- fallback warning when the local model is unavailable;
- candidate cards with editable subject, attribute, value, category and
  confidence, plus the source sentence and temporal wording;
- source-grounded confidence and extraction method;
- approve state only after the API returns the created memory;
- rejection confirmation, then a rejected card kept for audit;
- "no facts found" and validation/network error states.

Approval refreshes the shared workspace snapshot, so the Explorer, dashboard,
timeline and graph update immediately. A success toast is shown only after the
approval response arrives.

---

## 13. Testing

```bash
cd backend
python -m pytest -q                        # 132 tests, no model required
python -m pytest tests/test_extraction.py -q
python -m pytest tests/test_candidates.py tests/test_extraction_api.py -q
```

Coverage added in Phase 4:

- rule extraction: single/multiple facts, education, skills, projects,
  preferences, goals, employer, location, interests, technology, negation;
- temporal expressions: current, previous, relative, since/until, ranges,
  month-only, ISO dates;
- categorization for all ten categories and the `Other` fallback;
- validation: empty fields, lengths, confidence bounds, invalid temporal
  intervals, unknown categories;
- LLM path with a fake client: valid JSON, markdown fences, hallucinated values,
  invalid JSON, model unavailable, engine fallback;
- candidates: persistence, filtering, approval, edits, duplicate approval,
  rejection, terminal states, provenance, historical interval;
- API: extract/preview/process, list/filter, 404/409/422, status, fallback
  reporting.

No automated test requires a running Ollama instance. The live model path was
exercised with a fake client; the local server was not installed in this
environment, so the availability detector correctly reports it as unavailable.

---

## 14. Limitations and phase boundary

- Rule extraction is intentionally narrow; unsupported phrasings yield no facts.
- LLM quality depends on the installed model; small models may miss facts. The
  application verifies grounding but cannot recover a fact the model omitted.
- Confidence scores are heuristics, not probabilities.
- Temporal reasoning resolves only explicit dates/years; relative expressions
  keep their wording.
- No embeddings, semantic retrieval or similarity search.
- No automatic contradiction detection or REPLACE/MODIFY/COEXIST decisions.
- No authentication; the workspace is a single demo user.
- Candidates are stored per request; there is no candidate editing endpoint yet
  (reviewer edits are sent with approval).
- Model installation is manual; the app never pulls a model.
