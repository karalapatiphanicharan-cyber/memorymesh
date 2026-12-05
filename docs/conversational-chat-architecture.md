# Phase 7 — Conversational AI, Personalized Answers and Chat Memory Management

Phase 7 turns the Phase 6 single-question chat into a multi-turn assistant with
conversation storage and controlled memory writes. It reuses Phases 4–6 rather
than replacing them:

- **Phase 4** extracts candidate facts.
- **Phase 5** matches those candidates against stored memories, detects
  conflicts, decides REPLACE/MODIFY/COEXIST/REJECT and applies the confirmed
  resolution with history, provenance and audit events.
- **Phase 6** embeds and retrieves memories and produces evidence-backed answers.
- **Phase 7** adds conversations, intent routing, bounded context and memory
  proposals that a human must approve.

> A chat message is never automatically a permanent memory. Extraction and
> conflict analysis only create a *proposal*. Approval is the only write path,
> and it goes through the existing Phase 4/5 services.

---

## 1. Architecture

```
backend/app/
├─ conversations/
│  ├─ conversation_repository.py   MongoDB access for conversations/messages/proposals
│  ├─ message_service.py           ordered messages + live proposal hydration
│  ├─ context_manager.py           bounded recent window, anaphora resolution
│  └─ conversation_service.py      CRUD, title generation, history
├─ chat/
│  ├─ intent_classifier.py         deterministic intents + optional LLM tie-break
│  ├─ memory_context.py            retrieval-backed related/deletion lookups
│  ├─ citation_builder.py          citations from real retrieved records
│  ├─ memory_proposal_service.py   candidate + Phase 5 analysis wrapper
│  ├─ response_generator.py        Phase 6 answers, general chat, wording
│  ├─ prompt_builder.py            local-model prompts
│  └─ chat_service.py              turn orchestration
├─ services/conversation_context_service.py
├─ schemas/conversation.py, schemas/chat.py
└─ api/routes/conversations.py, api/routes/chat.py
```

There is exactly one semantic search implementation (`RetrievalService`) and one
conflict decision engine (`DecisionEngine` → `ResolutionEngine`).

---

## 2. Data model

Three new collections; existing memory documents are unchanged.

### `conversations`

| Field | Meaning |
| --- | --- |
| `conversation_id` | public `conv_…` identifier |
| `title` | generated from the first meaningful user message |
| `created_at`, `updated_at`, `last_message_at` | UTC timestamps |
| `message_count` | stored message count |
| `status` | `active` or `archived` |
| `metadata` | pending-clarification state; no memory copies |

### `conversation_messages`

| Field | Meaning |
| --- | --- |
| `message_id` | public `msg_…` identifier |
| `conversation_id` | owning conversation |
| `role` | `user`, `assistant` or `system` |
| `content` | message text |
| `sequence` | monotonic order inside the conversation |
| `created_at` | UTC timestamp |
| `response_status` | `ok` or `error` |
| `intent` | classified intent of the assistant turn |
| `citations` | compact references to real memory IDs |
| `proposal_ids` | references hydrated live from `memory_proposals` |
| `client_message_id` | optional idempotency key for duplicate submissions |

Proposal documents are referenced, not copied into messages, so an edited or
approved proposal is always displayed in its current state.

### `memory_proposals`

A proposal wraps a real Phase 4 `candidate_id` and its Phase 5 `analysis`
snapshot. Delete proposals reference `target_memory_id` instead. Proposal fields
include `kind` (`add`/`update`/`delete`), `status`
(`pending`/`duplicate`/`approved`/`rejected`), the proposed fields, matched
existing memories, the decision, explanation, temporal analysis, review status
and the final `memory_id`.

Indexes: unique `conversation_id`/`message_id`/`proposal_id`,
`(conversation_id, sequence)` for replay, `(conversation_id, created_at)` and
status/candidate indexes for the proposal queue.

---

## 3. Conversation lifecycle

1. `POST /api/conversations` creates an empty conversation. Empty conversations
   are valid and listed normally.
2. The first user turn replaces `New conversation` with a deterministic
   truncation of that message (no generated wording).
3. Each turn writes the user message, computes the reply, then writes the
   assistant message.
4. Messages are read by `sequence` ascending with bounded pagination.
5. `PATCH` renames or archives. An archived conversation cannot accept messages.
6. `DELETE` removes the conversation and its messages. Stored memories, their
   history and audit events are untouched. Proposals are retained as audit rows.

Duplicate submissions are suppressed when the client sends the same
`client_message_id` for the same conversation: the stored assistant reply is
returned with `deduplicated: true` and no new messages are written.

---

## 4. Turn processing

```
validate conversation (exists, active, message size)
  → persist user turn
  → load bounded recent context (excluding the current turn)
  → classify intent
  → route:
       ASK_MEMORY          → resolve references → Phase 6 retrieval/answer → citations
       ADD_MEMORY/UPDDATE  → Phase 4 extraction → Phase 6 related lookup
                             → Phase 5 analysis → proposal(s)
       DELETE_MEMORY       → Phase 6 identification → exact target or clarification
                             → deletion proposal (confirmation required)
       GENERAL_CONVERSATION→ local model or deterministic fallback
       CLARIFICATION       → continue the pending request
       UNKNOWN             → clarification question
  → persist assistant turn (citations, proposal IDs, metadata)
```

The classifier never writes. Proposal creation persists candidates and analysis
only; no memory is created, changed or archived.

---

## 5. Intent types

| Intent | Example | Effect |
| --- | --- | --- |
| `ASK_MEMORY` | "Which university do I study at?" | retrieval answer + citations |
| `ADD_MEMORY` | "I recently started learning Rust." | extraction → proposal |
| `UPDATE_MEMORY` | "I no longer live in Hyderabad." | extraction → conflict analysis → proposal |
| `DELETE_MEMORY` | "Forget my old project." | identify target → confirmation proposal |
| `GENERAL_CONVERSATION` | "Tell me a joke." | optional local model, no citations |
| `CLARIFICATION` | "Gitam University" after a question | continues the pending request |
| `UNKNOWN` | unclear text | clarification question |

Deterministic rules run first. Destructive wording (`forget`, `delete`, …) is
never classified by a model. When a turn would otherwise be `UNKNOWN`, the local
Ollama model may disambiguate between non-destructive labels only; its answer is
validated against the fixed enum.

---

## 6. Multi-turn context

`ContextManager` keeps the last `CHAT_CONTEXT_MESSAGES` turns (default 6) and at
most `CHAT_CONTEXT_MAX_CHARS` (default 2400). The whole history is never sent to
the model.

- A follow-up containing anaphora (`there`, `that`, `it`, …) inherits the
  previous user question as retrieval wording, e.g. "Which university am I
  studying at?" + "Which degree am I pursuing there?".
- With no history, an ambiguous reference produces a clarification question
  instead of a guess.
- Conversation text is provided to the answer model as context only and is
  explicitly labelled as **not evidence**. Personal facts still come only from
  retrieved memories.
- A follow-up never mutates a memory. Only an approved proposal can.

---

## 7. Memory proposals

### New fact

1. Phase 4 extraction produces candidates.
2. Each candidate is persisted as a `pending_review` candidate.
3. Phase 5 analysis runs against all non-archived memories (read-only).
4. Related memories come from a Phase 6 search for the same statement.
5. A proposal is created with the proposed fields, matched memories and the
   analysed decision.
6. A duplicate (same subject/attribute/value) becomes `status: duplicate` with an
   explanation and cannot be approved.
7. The user approves, edits (re-running Phase 5 analysis) or rejects.
8. Approval calls `ReasoningService.resolve` with the analysed decision and
   `confirmed=True`; the resolution engine creates the memory, links related
   records, writes history/audit rows, and Phase 6 refreshes embeddings.

### Correction

The same flow with `kind: update`. The proposal shows the existing memory, the
proposed value, the conflict type, the proposed REPLACE/MODIFY/COEXIST decision,
its explanation and temporal implications. The reviewer may override the
decision before approval. Nothing changes until approval; REPLACE keeps the old
record as history and adds `SUPERSEDES`.

### Deletion

1. Semantic retrieval looks for current memories with a stricter floor
   (`CHAT_DELETE_MIN_SIMILARITY`, calibrated to 0.35 for MiniLM).
2. If the best match is not clearly ahead of the runner-up, or retrieval is
   unavailable, the assistant asks for clarification. It never guesses.
3. A delete proposal shows the exact memory and states that history is retained.
4. Approval calls the existing archive service. The record is soft-deleted,
   excluded from retrieval, and its history/audit rows remain.
5. A separate conversation delete action never touches memories.

---

## 8. Citations

Citations are built exclusively from the Phase 6 evidence package. Each citation
contains a real `memory_id`, category, attribute, value, status, validity window
and source text when available. The frontend links each citation to
`/memories?memory=<id>`. General conversation turns carry no citations, and no
memory ID is ever synthesised.

---

## 9. Response rules

- Personal-memory answers use only retrieved evidence.
- With no evidence, the exact Phase 6 refusal is returned and no model is called.
- Ollama is optional. Without it, answers use the deterministic retrieval
  summary and general chat uses a clearly labelled fallback.
- The assistant never claims a memory was saved, changed or deleted before the
  corresponding API call succeeds. Success text comes from the backend result.
- Internal prompts, similarity scores and debug data are not shown in the UI.

---

## 10. API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/conversations` | create |
| GET | `/api/conversations` | list (status/search/pagination) |
| GET | `/api/conversations/{id}` | read |
| PATCH | `/api/conversations/{id}` | rename / archive |
| DELETE | `/api/conversations/{id}` | delete conversation + messages |
| GET | `/api/conversations/{id}/messages` | paginated history |
| GET | `/api/conversations/{id}/proposals` | proposals in a conversation |
| POST | `/api/chat/{id}/message` | one conversational turn |
| GET | `/api/chat/{id}/history` | history with citations and proposals |
| GET | `/api/chat/proposals/{id}` | one proposal |
| PATCH | `/api/chat/proposals/{id}` | edit + re-analyse |
| POST | `/api/chat/proposals/{id}/approve` | apply (creates/changes/archives) |
| POST | `/api/chat/proposals/{id}/reject` | reject, create nothing |

---

## 11. Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `CHAT_CONTEXT_MESSAGES` | 6 | recent turns included |
| `CHAT_CONTEXT_MAX_CHARS` | 2400 | context size cap |
| `CHAT_MAX_MESSAGE_CHARS` | 4000 | request size bound |
| `CHAT_INTENT_LLM_ENABLED` | true | allow local-model intent tie-break |
| `CHAT_DELETE_MIN_SIMILARITY` | 0.35 | deletion match floor (MiniLM-calibrated) |
| `CHAT_RELATED_TOP_K` | 5 | related-memory suggestions |

Embedding, retrieval, reasoning and Ollama settings are unchanged from Phases
4–6.

---

## 12. Tests

- Backend: `cd backend && python -m pytest -q` — conversation CRUD, ordering and
  pagination, conversation deletion preserving memories, intent rules,
  multi-turn reference resolution, retrieval answers and refusal, proposal
  creation/approval/editing/rejection, duplicates, conflict-aware REPLACE with
  history, confirmed deletion and archive, citation generation, Ollama fallback,
  invalid IDs and duplicate client requests.
- Frontend: `cd frontend && npm test` — conversation sidebar actions, sending,
  switching, citation and proposal rendering, approve/edit/reject, deletion
  confirmation, loading/error states.

Tests never download the embedding model (`tests/conftest.py` disables sync and
`tests/fakes.py` provides deterministic doubles). Reasoning and resolution are
deterministic; the local LLM is not required for any test.

---

## 13. Known limitations

- No authentication; one demo workspace.
- The intent classifier is rule-based. The optional LLM only disambiguates
  `UNKNOWN`, and a model can never classify a message as destructive.
- Reference resolution is heuristic (previous user question + anaphora list),
  not a full coreference model.
- A correction sentence that restates the old value and the new value produces
  an extra duplicate candidate internally; duplicate proposals are hidden when a
  real change was produced, and candidates remain for audit.
- Deletion proposals are single-target. Ambiguous requests ask for a clearer
  description rather than offering an interactive picker.
- Conversations are single-workspace and have no per-user isolation.
- Archiving a memory keeps its embedding record (excluded from retrieval by
  status) so history can be inspected; it is not physically removed.
- Chat-driven approvals use the existing resolution engine; transactions require
  a replica set, with the tested compensating rollback on standalone MongoDB.
