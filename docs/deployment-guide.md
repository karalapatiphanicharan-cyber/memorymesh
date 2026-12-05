# MemoryMesh Deployment Guide

This guide describes a practical low-cost deployment. Nothing in this document
was deployed automatically; the configuration was verified locally (builds,
Compose config and Docker images) as reported in the Phase 8 final report.

## Recommended architecture

```
Browser
  │
  ├── Static frontend (Vercel / Render Static / nginx)
  │        VITE_API_BASE_URL = https://<api-host>
  │
  └── FastAPI API (Render Docker web service)
           │
           ├── MongoDB Atlas (required)
           └── Local embedding model (optional, CPU)
                   Ollama (optional, usually local only)
```

**Cost reality:** a free Render web service sleeps after inactivity, has limited
RAM and a slow cold start. `sentence-transformers` + CPU torch can fit in ~512 MB
for MiniLM, but the first request downloads the model and may exceed the boot
timeout. Ollama is not available on standard free Python hosts. Plan for
**degraded mode** (`EMBEDDING_ENABLED=false`, rule extraction, exact search) if
the instance is too small.

---

## 1. MongoDB Atlas

1. Create a free M0 cluster.
2. Create a database user with read/write access to one database. Do not reuse
   an admin user.
3. Network access: allow the Render egress addresses. For a quick demo, `0.0.0.0/0`
   works but is not recommended; restrict it where possible.
4. Copy the SRV connection string and substitute the database user password.
5. Set `MONGODB_URI` and `DATABASE_NAME` in the backend environment. Never put
   the URI in the frontend or in a committed file.
6. Indexes are created idempotently at startup. Startup never deletes data and
   never seeds automatically.
7. To load the demo dataset manually (destructive with `--force`):

   ```bash
   cd backend
   python -m app.database.seed          # only when empty
   python -m app.database.seed --force  # replaces project collections
   curl -X POST "$API/api/embeddings/backfill" \
     -H "Content-Type: application/json" -d '{"limit":50}'
   ```

### Backup and restore

- Atlas M0: use **Cluster → Backup** or `mongodump`/`mongorestore` from MongoDB
  Database Tools with a least-privilege user.
- Local:

  ```bash
  mongodump --uri "$MONGODB_URI" --db memorymesh --out backup/
  mongorestore --uri "$MONGODB_URI" --db memorymesh backup/memorymesh
  ```

- The app has no destructive migration. Restoring a dump restores memories,
  history, conflicts, events, embeddings, conversations and proposals together.
- Embeddings are model-specific. After changing `EMBEDDING_MODEL`, run the
  backfill so vectors and dimensions match; the API reports a dimension mismatch
  instead of returning wrong results.

---

## 2. Backend on Render (Docker)

1. Push the repository to GitHub (this workspace is not a git repository yet).
2. In Render, create a **Blueprint** from `render.yaml`, or a Web Service with:
   - Runtime: Docker
   - Dockerfile: `backend/Dockerfile`
   - Context: `backend`
   - Health check path: `/ready`
3. Set secrets in the Render dashboard (never in `render.yaml`):
   - `MONGODB_URI`
   - `CORS_ORIGINS=https://<your-frontend-domain>` (exact origin, no `*`)
4. `render.yaml` already sets `ENVIRONMENT=production`, `TRUST_PROXY_HEADERS=true`,
   CPU embeddings and rate limits.
5. Deploy. `GET /ready` must return 200. `GET /api/system/status` shows the active
   mode and capabilities.
6. Free instances sleep. The first request after sleep can take tens of seconds;
   the frontend timeout is 60 seconds by default.

### Exact production start command (non-Docker hosts)

```bash
pip install -r backend/requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port "$PORT" --proxy-headers
```

Run from `backend/`. Do not use `--reload` in production.

### Required environment

| Variable | Required | Notes |
| --- | --- | --- |
| `MONGODB_URI` | yes | Atlas SRV or local URI. |
| `DATABASE_NAME` | yes | Default `memorymesh`. |
| `ENVIRONMENT` | yes | `production` fails fast on missing DB/CORS. |
| `CORS_ORIGINS` | yes (production) | Exact frontend origin(s). |
| `EMBEDDING_ENABLED` | recommended | `false` for explicit degraded mode. |
| `HF_HOME` | recommended | Writable cache for the model. |
| `OLLAMA_BASE_URL` | optional | Usually unreachable in cloud; fallback rules run. |
| `RATE_LIMIT_*` | optional | In-process per worker; defaults are safe for a demo. |

---

## 3. Frontend on Vercel

1. Import the repository, set **Root Directory** to `frontend`.
2. Framework preset: Vite. Build `npm run build`, output `dist`.
3. Environment variable: `VITE_API_BASE_URL=https://<api-host>` (no trailing slash).
4. `frontend/vercel.json` provides the SPA rewrite and static security headers.
5. Deploy, then add the resulting origin to the backend `CORS_ORIGINS` and restart
   the API.
6. Verify that the browser requests the deployed API, not localhost.

> The API URL is compiled into the static bundle. Changing it requires a rebuild.

### Alternative: static nginx container

```bash
docker build -t memorymesh-web \
  --build-arg VITE_API_BASE_URL=https://<api-host> ./frontend
docker run --rm -p 8080:80 memorymesh-web
```

`frontend/nginx.conf` handles SPA fallback and asset caching.

---

## 4. Docker Compose (local full stack)

```bash
docker compose up --build
```

- Frontend: <http://localhost:8080>
- API: <http://localhost:8000> · docs: <http://localhost:8000/docs>
- MongoDB: `localhost:27017` with a persistent volume.
- Seed the demo once the API is healthy:

  ```bash
  docker compose exec backend python -m app.database.seed --force
  curl -X POST http://localhost:8000/api/embeddings/backfill \
    -H "Content-Type: application/json" -d '{"limit":50}'
  ```

- The embedding model is not baked into the image. It downloads into the
  `hf_cache` volume on first semantic request, or set `EMBEDDING_ENABLED=false`.
- Ollama is not containerized. If it runs on the host, `OLLAMA_BASE_URL` is
  already set to `http://host.docker.internal:11434` (Docker Desktop). On Linux,
  use the host gateway address instead.

---

## 5. AI modes

### Full AI mode

- MongoDB connected.
- Embedding model enabled and loadable.
- Ollama reachable with the configured model.
- `/api/system/status` reports `mode: "full"`.

### Degraded mode

- MongoDB connected.
- Either embeddings are disabled/unavailable, or Ollama is unavailable.
- Memory CRUD, exact search, graph, timeline, conversations and rule-based
  extraction remain available.
- Chat answers that require semantic retrieval report unavailability instead of
  inventing evidence.
- The UI shows a **Degraded mode** banner with the actual reasons.

### Offline

- MongoDB unavailable. `/ready` returns 503, data routes return 503, the UI shows
  an offline banner. Liveness (`/health`) still returns 200.

Do not advertise full AI capability on a host that cannot load the model. Use
`/api/system/status` as the source of truth.

---

## 6. CORS and security settings

- Production CORS accepts exact origins only; wildcards are rejected at startup.
- `X-Request-ID`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`
  and a restrictive `Permissions-Policy` are sent by the API.
- Request bodies over `MAX_REQUEST_BYTES` (default 1 MiB) return 413.
- Expensive routes are limited in-process (20 requests/minute by default per
  client). Behind multiple workers or instances this is **per process**; use a
  shared limiter if you need a global guarantee.
- `TRUST_PROXY_HEADERS=true` only when a trusted proxy overwrites
  `X-Forwarded-For`; otherwise clients can spoof their rate-limit key.
- Docs (`/docs`, `/redoc`, `/openapi.json`) can be disabled with
  `DOCS_ENABLED=false`.

---

## 7. Post-deployment verification

```bash
curl -sS https://<api-host>/health
curl -sS https://<api-host>/ready
curl -sS https://<api-host>/api/system/status
curl -sS -I https://<frontend-host>/
```

Check:

1. `/ready` is 200.
2. `/api/system/status` reports the expected mode and database connection.
3. The frontend loads, navigation works, and the dashboard shows live counts.
4. A memory can be created and appears in MongoDB.
5. Chat answers cite stored memories, or clearly report insufficient evidence.
6. A memory proposal requires explicit approval.
7. No `localhost` API URL appears in the deployed bundle
   (`grep -R "127.0.0.1:8000" dist/assets` should find nothing).
8. CORS allows the frontend origin and rejects an unknown origin.

---

## 8. Known hosting limitations

- Free backend instances sleep and cold-start; the embedding model may take
  longer than the platform's startup window.
- Model download requires writable disk and memory. If unavailable, disable
  embeddings and document the degraded mode.
- Ollama is generally unavailable on free managed Python hosts; it is optional.
- In-memory rate limits are not shared across workers.
- No authentication exists. A public deployment is a shared demo workspace.
- No deployment URL is claimed in this repository because no deployment was
  performed in Phase 8.
