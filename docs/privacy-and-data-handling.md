# Privacy and Data Handling

MemoryMesh stores personal information by design. This document describes exactly
what is stored, where it goes, and what deletion does. It does **not** claim
end-to-end encryption or complete erasure, because neither is implemented.

## 1. What is stored

| Data | Collection | Contents |
| --- | --- | --- |
| Memories | `memories` | Subject, attribute, value, category, status, confidence, context, validity window, source label, timestamps |
| Versions | `memory_history` | Immutable snapshot of a memory at a change |
| Provenance | `memory_sources` | Source type, reference and description |
| Relations | `memory_relations` | Typed links between memories |
| Conflicts | `memory_conflicts` | Contradiction type, explanation, status, resolution, reviewer note |
| Audit | `memory_events` | Event type, memory ID, summary, timestamp |
| Candidates | `memory_candidates` | Extracted facts, review state, rejection reason |
| Embeddings | `memory_embeddings` | 384-float vector, model name, dimension, content hash |
| Conversations | `conversations`, `conversation_messages` | Title, roles, message text, intent, citations, proposal references |
| Proposals | `memory_proposals` | Proposed fact, matched memories, decision, status, note |
| Logs | Process/host logs | Request method/path/status/duration, request ID, error class; no bodies, headers or query strings |

The demo dataset also contains synthetic personal facts. It is demonstration data,
not a real person's record.

## 2. Where data lives

- **MongoDB** (local or Atlas) stores all application records. Data is plaintext
  at the database level unless the operator enables Atlas encryption features.
- **The browser** holds the current workspace snapshot in memory; there is no
  authentication and no long-lived personal data in local storage.
- **Embeddings** are generated on the API host by Sentence Transformers. The
  vector and its source text are stored in MongoDB. Memory text is not sent to a
  hosted embedding API.
- **Ollama**, if configured, runs wherever `OLLAMA_BASE_URL` points. If an operator
  points it at a remote host, prompts containing memory text leave the API host;
  that is the operator's configuration choice, not a built-in cloud dependency.
- **Hosting logs** are controlled by the deployment platform. The app avoids
  logging bodies and secrets, but platform access logs may still record IP
  addresses and URLs.

## 3. Conversation vs. long-term memory

Conversation messages are stored separately and are **not** memories. A chat
message produces a proposal; only approval writes a memory. Citations reference
real memory IDs; messages store proposal IDs, not copies of memory records.

Deleting a conversation deletes its messages and proposal references but leaves
every permanent memory, history row and audit event intact.

## 4. User controls

| Action | Endpoint / UI | Effect |
| --- | --- | --- |
| Inspect memory | Explorer / `GET /api/memories/{id}` | Full record, history, events |
| Edit memory | Explorer / `PUT` | New version; previous state preserved |
| Archive memory | Explorer / `DELETE` | Status `archived`; excluded from retrieval |
| Reject proposal | Chat / proposal reject | Nothing written; proposal retained for audit |
| Delete conversation | Chat sidebar / `DELETE /api/conversations/{id}` | Messages removed; memories untouched |
| Export snapshot | Settings → Data management | Browser download of loaded records |
| Delete all | Not implemented | No bulk-delete endpoint by design |

## 5. What deletion does not do

- **Archive is not hard delete.** The memory row, its history, relations, sources
  and audit events remain in MongoDB. Archived memories are excluded from normal
  retrieval but can still be inspected in the database.
- **Audit and history are append-only.** They are retained to preserve provenance.
- **Proposals are retained after rejection or conversation deletion** as audit
  records; they are never active memories.
- **Backups are outside the app.** Atlas or `mongodump` backups may retain deleted
  or archived records until the backup retention period expires.
- **No cryptographic erasure.** There is no per-user encryption key to destroy.

If complete erasure is required, it must be performed by the operator at the
database/backup level, not through the current UI.

## 6. External providers

- No paid LLM API, no hosted embedding API, no analytics SDK and no advertising
  tracker are integrated.
- Ollama is optional and local by default.
- The frontend sends data only to the configured `VITE_API_BASE_URL`.
- MongoDB credentials stay server-side; the frontend bundle contains no secrets.

## 7. Security and access limitations

- **No authentication or per-user isolation.** Every visitor to a deployment
  shares one workspace. Do not deploy with sensitive personal data.
- No role-based access control, audit of human identity, or account deletion.
- CORS, rate limits, request-size limits and security headers reduce casual abuse
  but do not make a public deployment private.
- The database is not encrypted by the application; rely on Atlas encryption and
  network controls if needed.
- Logs are retained according to the hosting provider's policy.

## 8. Operator checklist

1. Use a least-privilege MongoDB user and restrict network access.
2. Never commit `backend/.env`; use the hosting provider's secret store.
3. Set `CORS_ORIGINS` to the exact frontend origin.
4. Decide whether embeddings and Ollama are appropriate for the host and data.
5. Do not point `OLLAMA_BASE_URL` at an untrusted remote service with personal
   data.
6. Configure Atlas backups and a retention policy.
7. State clearly in a public demo that the workspace is shared and synthetic.
