# Environment Setup

## Files

- `backend/.env.example` → copy to `backend/.env` (ignored by git).
- `frontend/.env.example` → copy to `frontend/.env` (ignored by git).
- Never commit real credentials. The frontend never receives MongoDB or provider
  secrets.

## Backend variables

| Variable | Default | Required | Description |
| --- | --- | --- | --- |
| `MONGODB_URI` | empty | production | Mongo connection string. |
| `DATABASE_NAME` | `memorymesh` | no | Database name. |
| `ENVIRONMENT` | `development` | no | `development` or `production`. |
| `LOG_LEVEL` | `INFO` | no | Standard logging level. |
| `LOG_JSON` | production default | no | Force JSON or text logs. |
| `DOCS_ENABLED` | `true` | no | Serve `/docs`, `/redoc`, `/openapi.json`. |
| `CORS_ORIGINS` | empty | production | Comma-separated exact origins. |
| `FRONTEND_URL` | `http://localhost:5173` | no | Legacy single origin. |
| `FRONTEND_URLS` | empty | no | Legacy extra origins. |
| `MONGO_TIMEOUT_MS` | `5000` | no | Server selection/connect timeout. |
| `MONGO_MAX_POOL_SIZE` | `50` | no | PyMongo pool maximum. |
| `MONGO_MIN_POOL_SIZE` | `1` | no | PyMongo pool minimum. |
| `MAX_REQUEST_BYTES` | `1048576` | no | Content-Length limit. |
| `RATE_LIMIT_ENABLED` | `true` | no | Enable in-process limiter. |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | no | Window size. |
| `RATE_LIMIT_REQUESTS` | `120` | no | General requests per window. |
| `EXPENSIVE_RATE_LIMIT_REQUESTS` | `20` | no | AI/chat/extraction requests per window. |
| `TRUST_PROXY_HEADERS` | `false` | no | Use `X-Forwarded-For`; only behind a trusted proxy. |
| `MAX_PAGE_SIZE` | `100` | no | Pagination cap. |
| `DEFAULT_PAGE_SIZE` | `20` | no | Default page size. |
| `EXTRACTION_PROVIDER` | `auto` | no | `auto`, `ollama` or `rules`. |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | no | Local Ollama server. |
| `OLLAMA_MODEL` | `llama3.2:3b` | no | Installed model name. |
| `OLLAMA_TIMEOUT_SECONDS` | `30` | no | LLM request timeout. |
| `EXTRACTION_FALLBACK_ENABLED` | `true` | no | Rule fallback when Ollama fails. |
| `EXTRACTION_MAX_CANDIDATES` | `20` | no | Candidate cap per message. |
| `REASONING_*` | see example | no | Decision thresholds and match cap. |
| `EMBEDDING_ENABLED` | `true` | no | Disable for explicit degraded mode. |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | no | Local model. |
| `EMBEDDING_DEVICE` | `cpu` | no | `cpu`, `cuda`, `mps` where available. |
| `EMBEDDING_BATCH_SIZE` | `32` | no | Batch size. |
| `RETRIEVAL_TOP_K` | `5` | no | Default results. |
| `RETRIEVAL_MAX_TOP_K` | `25` | no | Request cap. |
| `RETRIEVAL_MIN_SIMILARITY` | `0.30` | no | Calibrated MiniLM floor. |
| `RETRIEVAL_CONTEXT_LIMIT` | `6` | no | Evidence context cap. |
| `GRAPH_*` | see example | no | Semantic suggestion limits. |
| `CHAT_*` | see example | no | Context, message size, deletion floor. |

## Frontend variables

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000` | Public API origin, no trailing slash. |
| `VITE_API_TIMEOUT_MS` | `60000` | Client request timeout (minimum 1000). |

Vite inlines these at **build time**. Rebuild after changing them. Never put
secrets in `VITE_*` variables — they are visible in the browser bundle.

## Development profile

```ini
ENVIRONMENT=development
MONGODB_URI=mongodb://127.0.0.1:27017
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
EMBEDDING_ENABLED=true
EXTRACTION_PROVIDER=auto
RATE_LIMIT_ENABLED=true
```

Development logs are human-readable. A missing database is allowed so `/health`
and `/ready` can explain the problem.

## Production profile

```ini
ENVIRONMENT=production
MONGODB_URI=mongodb+srv://<user>:<password>@<cluster>/...
DATABASE_NAME=memorymesh
CORS_ORIGINS=https://your-frontend.example
LOG_LEVEL=INFO
DOCS_ENABLED=false
TRUST_PROXY_HEADERS=true
EMBEDDING_ENABLED=true
EMBEDDING_DEVICE=cpu
HF_HOME=/home/app/.cache/huggingface
RATE_LIMIT_REQUESTS=120
EXPENSIVE_RATE_LIMIT_REQUESTS=20
```

At startup, production fails if `MONGODB_URI` is missing, no CORS origin is
configured, a wildcard origin is supplied, or limits are invalid. The error names
the missing value but never prints credentials.

## Minimal / degraded profile

For a small host that cannot hold the model:

```ini
EMBEDDING_ENABLED=false
EXTRACTION_PROVIDER=rules
```

Memory CRUD, exact search, graph, timeline, conversations and rule extraction work.
The API reports `mode: degraded`; the UI shows the banner. There are no fabricated
semantic results.

## Ollama profile

```bash
ollama pull llama3.2:3b
ollama serve
```

```ini
EXTRACTION_PROVIDER=auto
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
OLLAMA_TIMEOUT_SECONDS=30
```

System status probes Ollama at most every five seconds and never blocks startup.

## Checking configuration

```bash
curl -s http://127.0.0.1:8000/ready
curl -s http://127.0.0.1:8000/api/system/status
```

`/ready` checks the database only. `/api/system/status` reports the active mode,
database, embeddings and LLM without exposing credentials or paths.
