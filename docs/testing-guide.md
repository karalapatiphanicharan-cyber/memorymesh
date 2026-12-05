# Testing Guide

## Summary

| Suite | Command | Tests | Isolation |
| --- | --- | --- | --- |
| Backend | `cd backend && .venv/Scripts/python -m pytest -q` | 273 | mongomock, embeddings disabled |
| Frontend unit/component | `cd frontend && npm test` | 25 | jsdom, mocked services |
| Frontend build | `cd frontend && npm run build` | — | static output |
| Browser E2E | `cd frontend && npm run test:e2e` | 5 | `memorymesh_e2e` database |

Tests never touch the configured Atlas or demo database. Backend tests never
download the embedding model.

## Backend tests

```bash
cd backend
.venv/Scripts/python -m pytest -q
# Linux/macOS: .venv/bin/python -m pytest -q
```

Coverage includes health/readiness, middleware (headers, request IDs, body limits,
rate limits, CORS), configuration validation, memory CRUD and history, relations,
conflicts and resolution, extraction and candidate review, embeddings, semantic
retrieval, temporal filtering, graph suggestions, analytics, conversation CRUD,
multi-turn context, intents, citations, proposals, approval/rejection, deletion
and embedding synchronization.

Fixtures live in `backend/tests/conftest.py`; deterministic embedding doubles are
in `backend/tests/fakes.py`. Add new tests next to the domain they cover.

## Frontend unit/component tests

```bash
cd frontend
npm test
npm run test:watch
```

Vitest excludes `e2e/` so Playwright specs are not collected. Tests cover the
conversation sidebar, proposal card actions, conversation window and chat session
hook (loading, errors, approval, switching, duplicates).

## Browser E2E (Playwright)

The suite covers:

1. All seven primary routes load, navigation works, no console/page errors.
2. Memory creation appears in the UI and API, writes an audit event, has an
   embedding, and can be archived.
3. Chat answers with citations, resolves a follow-up, proposes a new fact,
   requires approval, and conversation deletion keeps the memory.
4. Settings exports a valid JSON workspace snapshot.
5. Mobile navigation opens and routes.

### Prerequisites

- MongoDB reachable at `MONGODB_URI` (the local demo `mongod` is fine).
- Backend virtualenv and frontend dependencies installed.
- Chromium: `cd frontend && npx playwright install chromium`.

### Setup (PowerShell / Git Bash)

Use a separate database and ports so the demo is untouched.

```bash
# 1. Seed the E2E database
cd backend
DATABASE_NAME=memorymesh_e2e .venv/Scripts/python -m app.database.seed --force

# 2. Start the E2E API on :8001 (leave it running)
DATABASE_NAME=memorymesh_e2e \
CORS_ORIGINS=http://127.0.0.1:4173 \
RATE_LIMIT_ENABLED=false \
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001

# 3. Embed seeded memories (first run downloads the model)
curl -X POST http://127.0.0.1:8001/api/embeddings/backfill \
  -H "Content-Type: application/json" -d '{"limit":50}'

# 4. Build the frontend against the E2E API
cd ../frontend
VITE_API_BASE_URL=http://127.0.0.1:8001 npm run build

# 5. Serve the build on :4173 (leave it running)
npm run preview -- --host 127.0.0.1 --port 4173

# 6. Run the suite
E2E_API_URL=http://127.0.0.1:8001 \
E2E_BASE_URL=http://127.0.0.1:4173 \
npx playwright test
```

On Windows PowerShell, set environment variables with
`$env:DATABASE_NAME="memorymesh_e2e"` before the command instead of the inline
`VAR=value` form.

### Notes

- `RATE_LIMIT_ENABLED=false` keeps repeated runs deterministic. Rate limiting is
  covered by backend tests.
- The chat spec requires sealed evidence from the seeded data and embedding
  backfill. If semantic retrieval is disabled, that spec will report degraded
  behavior instead of citations and should be treated as environment failure.
- Tests archive their created memory and delete their conversation; the E2E
  database can still accumulate audit rows. Re-seed it when needed.
- Traces and screenshots are written to `frontend/test-results/` on failure
  (ignored by git).

## Manual acceptance check

1. `/ready` returns 200 and `/api/system/status` reports the expected mode.
2. Create a memory; confirm it in Explorer, API, timeline and dashboard counts.
3. Ask a question in chat; confirm citations point to existing memories.
4. Share a new fact; confirm no memory exists until approval.
5. Create a conflicting fact; confirm the old record remains current until
   approval and becomes historical afterward.
6. Delete a conversation; confirm memories still exist.
7. Disconnect MongoDB; confirm `/health` stays 200, `/ready` is 503 and data routes
   return a safe 503 envelope.
8. Disable embeddings; confirm semantic endpoints report `503
   EMBEDDING_UNAVAILABLE` and basic memory management still works.

## What the tests do not cover

- Real Atlas network/permission failures.
- A deployed hosting environment (Render/Vercel/Auth0/etc.).
- Docker image builds in this workspace (Docker daemon was unavailable).
- Screen-reader or automated accessibility audits.
- Multi-worker rate-limit behavior.
