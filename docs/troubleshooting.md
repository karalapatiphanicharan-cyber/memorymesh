# Troubleshooting

## Diagnostics first

```bash
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/ready
curl -s http://127.0.0.1:8000/api/system/status
```

- `/health` proves the process is alive.
- `/ready` proves MongoDB is reachable (503 otherwise).
- `/api/system/status` shows the active mode, embedding state and LLM state.
- Every response has `X-Request-ID`; use it to find the matching server log line.

## MongoDB

**`503 DATABASE_UNAVAILABLE` on data routes**
The API is running without a database. Check `MONGODB_URI`, that MongoDB is
running, and `/ready`. Development starts without a database on purpose; production
fails startup if the URI is missing.

**`ServerSelectionTimeoutError`**
- Local: start `mongod` or `docker compose up mongo`.
- Atlas: check the cluster is running, the database user exists, the password is
  URL-encoded, and the API host's IP is allowed in Network Access.
- Corporate networks may block port 27017 or SRV DNS.

**Index errors at startup**
Index creation is idempotent and non-fatal. Atlas users need permission to create
indexes. Missing indexes degrade performance, not correctness.

**`/ready` 503 but `/api/health` says connected**
Both ping the same client. If they disagree, restart the API; a stale client may
remain after a network drop.

## Semantic retrieval and embeddings

**`503 EMBEDDING_UNAVAILABLE`**
- The model could not load or the machine is offline without a cached model.
- Install dependencies: `pip install -r backend/requirements.txt`.
- Ensure writable cache/disk (`HF_HOME` in containers).
- Or set `EMBEDDING_ENABLED=false` to run explicit degraded mode; exact search and
  memory CRUD still work.

**First semantic request is very slow**
The model downloads once (~90 MB) and loads once per process. In containers,
persist `HF_HOME` so it is not downloaded on every restart.

**`EMBEDDING_DIMENSION_MISMATCH`**
The embedding model changed. Run:

```bash
curl -X POST http://127.0.0.1:8000/api/embeddings/backfill \
  -H "Content-Type: application/json" -d '{"force":true,"limit":500}'
```

Check `/api/embeddings/status` for missing/stale counts.

**Semantic results look weak**
MiniLM scores are modest; the default floor is `0.30`. Lowering it returns more
but weaker matches. Similarity is relevance, not proof. Use categories and
temporal modes to narrow results.

## Ollama and the local LLM

**System status says the LLM is unavailable**
Ollama is optional. Start it (`ollama serve`), pull the configured model
(`ollama pull llama3.2:3b`), and check `OLLAMA_BASE_URL`. Extraction falls back to
rules; chat still uses retrieval evidence.

**Model is installed but not detected**
The configured `OLLAMA_MODEL` must match `ollama list` (tags included, or the same
base name). Status is cached for five seconds.

**Timeouts**
Increase `OLLAMA_TIMEOUT_SECONDS`. On small hosts, prefer a smaller model or
`EXTRACTION_PROVIDER=rules`.

## HTTP and browser

**CORS error in the browser**
- Add the exact frontend origin to `CORS_ORIGINS` and restart the API.
- Include scheme and port (`https://app.example.com`, not a trailing slash).
- Production rejects `*`.
- A preflight requires `Content-Type`/`X-Request-ID` in allowed headers, which
  the API already permits.

**`429 RATE_LIMITED`**
Expensive routes default to 20 requests/minute per client per process. Wait for
`Retry-After`, or tune/disable the limiter. Behind a proxy, set
`TRUST_PROXY_HEADERS=true` only if the proxy overwrites `X-Forwarded-For`.

**`413 REQUEST_TOO_LARGE`**
The body exceeds `MAX_REQUEST_BYTES` (default 1 MiB). Reduce the payload; chat
messages are capped separately at `CHAT_MAX_MESSAGE_CHARS`.

**UI loads but every request fails**
The built bundle points at the wrong API. Check `VITE_API_BASE_URL`, rebuild the
frontend, and inspect the browser Network tab. `localhost` in a deployed bundle
means it was built without the production URL.

**Blank page after deployment**
- Confirm the SPA rewrite (`vercel.json` or nginx `try_files`).
- Check the browser console for a chunk-loading error.
- Ensure the static build was uploaded from `dist/`, not source.

**Settings page says degraded mode**
This is real capability reporting, not an error. Read the reasons in the banner or
`/api/system/status`. Core memory management remains available.

## Conversations and proposals

**404 conversation not found**
The conversation was deleted or belongs to a different database. Reload the chat
list.

**409 proposal already resolved / duplicate**
Approvals are one-way. A duplicate proposal ("already stored") cannot be approved.
Refresh the conversation to see the current state.

**Deletion asks for clarification**
Deletion requires a decisive semantic match with a clear margin. Use a more
specific description naming the memory's attribute/value.

**Proposal did not save**
The backend must confirm before the UI claims success. Check the toast/error and
the request ID in the logs. Nothing is written on a failed approval.

## Tests

**Backend tests cannot import `app`**
Run from `backend/`, not the repository root.

**Frontend `npm test` collects Playwright specs**
`vitest.config.ts` excludes `e2e/`. If you changed the config, restore the exclude.

**E2E chat has no citations**
The E2E database needs seeded memories and a completed embedding backfill. Ensure
`RATE_LIMIT_ENABLED=false` for the E2E API and use the isolated database; rerun the
backfill after reseeding.

## Docker and hosting

**`failed to connect to the docker API`**
Start Docker Desktop/engine. `docker compose config` validates the file without a
daemon; image builds require one.

**Backend image build is slow or runs out of memory**
The image installs CPU torch and Sentence Transformers. Use a host with sufficient
memory, or set `EMBEDDING_ENABLED=false` and accept degraded mode.

**Render free instance sleeps**
The first request cold-starts and may take tens of seconds. Increase the client
timeout if needed; the model may need more memory than the free plan provides.

**No data after redeploy**
Containers are stateless; MongoDB Atlas is the source of truth. Check
`DATABASE_NAME` and the URI. Startup never seeds automatically.

## Logs

- Local: the terminal running uvicorn.
- Docker: `docker compose logs -f backend`.
- Render: the service Logs tab; production emits JSON lines.
- Search by `X-Request-ID` from the failing response.
- Bodies, headers and credentials are not logged by the application.
