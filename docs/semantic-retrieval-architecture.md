# Phase 6 — Semantic Embeddings, Retrieval and Graph Enhancement

MemoryMesh Phase 6 adds a fully local semantic layer on top of the Phase 3–5
memory service. It does not replace extraction, conflict detection, temporal
reasoning or resolution; it makes stored memories findable by meaning and
produces answers that cite the memories used.

> **Semantic similarity is not contradiction detection.** A high cosine score
> means two texts are relevant to each other. It says nothing about truth.
> Similarity never creates `CONTRADICTS` or `SUPERSEDES`; those relationships
> remain the exclusive result of Phase 5 evidence and human decisions.

---

## 1. Architecture

```
backend/app/
├─ embeddings/
│  ├─ model.py              lazy singleton Sentence Transformer, dimension check
│  ├─ text_builder.py       deterministic memory → embedding text + content hash
│  ├─ embedding_service.py  generation, idempotence, backfill, coverage status
│  ├─ similarity.py         NumPy cosine similarity and vector validation
│  └─ index_manager.py      bounded in-memory matrix with a 30 s cache
├─ retrieval/
│  ├─ query_parser.py       temporal/category inference from the question
│  ├─ semantic_search.py    eligible-row filtering + cosine ranking
│  ├─ temporal_filter.py    CURRENT / HISTORICAL / ALL validity filtering
│  ├─ reranker.py           capped, explainable metadata bonuses
│  ├─ context_builder.py    bounded evidence package with provenance
│  └─ answer_service.py     Ollama answer or deterministic retrieval fallback
├─ graph/
│  ├─ graph_builder.py      NetworkX graph + semantic RELATED_TO suggestions
│  └─ graph_service.py      related-memory service (stored links first)
├─ services/
│  ├─ embedding_sync_service.py  lifecycle hooks (never block a write)
│  └─ retrieval_service.py       search + answer orchestration
└─ api/routes/
   ├─ embeddings.py         generate / backfill / status
   └─ retrieval.py          search / answer
```

The Phase 3 `GraphService` was extended in place; no second graph projection is
maintained.

## 2. Embedding model

- Model: `sentence-transformers/all-MiniLM-L6-v2`
- Execution: CPU by default (`EMBEDDING_DEVICE=cpu`)
- Dimension: 384 for this model, but the service reads the value returned by the
  model (`get_embedding_dimension`) and validates every batch against it.
- Loading: one lazy load per process through an `lru_cache`d wrapper; concurrent
  requests wait on a lock and never reload the model.
- Batch encoding: `EMBEDDING_BATCH_SIZE=32`, `normalize_embeddings=True`.
- Failure: import/load/encode failures raise `EmbeddingModelUnavailable`, which
  the API maps to `503 EMBEDDING_UNAVAILABLE`. Non-retrieval features continue to
  work.

### First-use download

Sentence Transformers downloads the model from the Hugging Face Hub on first
use and caches it in `~/.cache/huggingface`. No key is required (an `HF_TOKEN`
only raises rate limits). The model is not committed to the repository.

To prefetch deliberately:

```bash
cd backend
python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"
```

## 3. Embedded text

`text_builder.py` uses only existing memory fields:

```
Subject: User. Category: Education. Attribute: University. Value: Gitam University. Context: Undergraduate education.
```

The same format is used for every generation, which makes the content hash
stable. A SHA-256 hash of `version + text` is stored with each record; a memory is
re-embedded only when that hash changes or the model changes.

## 4. Storage

Separate `memory_embeddings` collection (keeps memory documents small):

```json
{
  "memory_id": "mem_1C35CF4D569B",
  "embedding": [0.0123, -0.0456, "…384 values"],
  "model_name": "sentence-transformers/all-MiniLM-L6-v2",
  "embedding_dimension": 384,
  "content_hash": "9f2c…",
  "text_version": "v1",
  "created_at": "2026-12-03T11:22:05Z",
  "updated_at": "2026-12-03T11:22:05Z"
}
```

Indexes (created idempotently at startup):

- unique `memory_id`
- `(model_name, embedding_dimension)`
- `updated_at` descending

Indexing is not done in MongoDB: embeddings are loaded into a NumPy matrix,
cached for 30 seconds and bounded to 5,000 records.

## 5. Synchronization

| Event | Behaviour |
| --- | --- |
| Memory created (`POST /memories`) | embedding generated |
| Memory edited (`PUT /memories/{id}`) | regenerated only if subject/attribute/value/category/context changed |
| Candidate approved (Phase 4) | follows the memory service, so it is embedded |
| Reasoning resolves REPLACE/MODIFY/COEXIST (Phase 5) | new/changed memories are embedded after the transaction commits |
| Memory archived | excluded from retrieval; record retained for history |
| Candidate rejected / duplicate REJECT | no embedding is generated |

Synchronization is best-effort by design: a memory write must not fail because
the local model is missing. Failures are logged, left visible as
`memories_missing`/`memories_stale` in `GET /api/embeddings/status`, and repaired
by `POST /api/embeddings/backfill`.

## 6. Retrieval pipeline

```
question
  → validation (Pydantic)
  → query parsing (category hint, temporal mode, year window)
  → local query embedding
  → metadata filtering (category, status, archived exclusion, validity)
  → NumPy cosine similarity on eligible rows only
  → threshold + Top-K
  → reranking (similarity + capped metadata bonus)
  → context package (bounded to RETRIEVAL_CONTEXT_LIMIT)
  → answer (Ollama or labelled retrieval fallback)
  → evidence with memory IDs, validity and sources
```

### Temporal modes

| Mode | Meaning |
| --- | --- |
| `CURRENT` | `valid_to` is null or in the future; status not archived |
| `HISTORICAL` | status `historical` or a closed interval |
| `ALL` | both, excluding archived |
| `AUTO` | infer from wording; conflicting cues return `ALL` and set `ambiguous_temporal_query` |

`AUTO` deliberately searches both histories when no cue exists, then prefers
currently-valid memories during reranking. An open interval is treated as
current, not honestly "unknown"; `validity.known = false` preserves that
uncertainty in the response. Questions containing an explicit year (e.g. "in
2019") become an overlapping date window. Dates are never invented.

### Reranking

`ranking_score = similarity + metadata_bonus`, where the bonus is capped at
`0.15` and only applies to candidates that already passed the similarity floor.
Bonuses: exact subject/attribute token matches, category match, value overlap,
current validity, and stored confidence. Both `similarity_score` and
`ranking_score` are returned; neither is a probability.

### Defaults

| Setting | Default | Rationale |
| --- | --- | --- |
| `RETRIEVAL_TOP_K` | 5 | small context |
| `RETRIEVAL_MAX_TOP_K` | 25 | bounded API input |
| `RETRIEVAL_MIN_SIMILARITY` | 0.30 | MiniLM cross-wording matches often score 0.30–0.45 |
| `RETRIEVAL_CONTEXT_LIMIT` | 6 | limits model input |
| `GRAPH_SEMANTIC_THRESHOLD` | 0.55 | conservative suggestion threshold |

## 7. Answer policy

1. If no memory passes the threshold, return exactly:
   `I couldn't find enough relevant information in your stored memories to answer this question.`
   No model is called and no evidence is invented.
2. If Ollama is reachable and the configured model is installed, answer with a
   prompt restricted to the evidence block.
3. Otherwise return a deterministic summary labelled `retrieval_fallback`.
4. Every response contains `evidence` with memory ID, value, category, validity,
   status, source label/text, similarity and ranking scores, plus a
   `confidence_note` explaining how the answer was produced.

The service never uses general model knowledge to fill gaps in personal memory.

## 8. Graph policy

- Stored Phase 5 relationships are authoritative and rendered as before.
- `include_semantic=true` adds `RELATED_TO` suggestions above the threshold,
  drawn as dashed violet edges. `GET /api/graph` defaults to `false` so existing
  graph payloads/tests remain stable; the frontend requests them.
- No self loops, no duplicate pairs and no pair that already has a stored
  relationship.
- Suggestions are never persisted and never produce `CONTRADICTS` or
  `SUPERSEDES`.
- `GET /api/memories/{id}/related` returns stored links first, then semantic
  suggestions, each marked `suggested: true` with its similarity score.

## 9. Configuration

| Variable | Default |
| --- | --- |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` |
| `EMBEDDING_DEVICE` | `cpu` |
| `EMBEDDING_BATCH_SIZE` | `32` |
| `EMBEDDING_ENABLED` | `true` |
| `RETRIEVAL_TOP_K` | `5` |
| `RETRIEVAL_MAX_TOP_K` | `25` |
| `RETRIEVAL_MIN_SIMILARITY` | `0.30` |
| `RETRIEVAL_CONTEXT_LIMIT` | `6` |
| `GRAPH_SEMANTIC_THRESHOLD` | `0.55` |
| `GRAPH_SEMANTIC_MAX_EDGES` | `60` |

## 10. Operational commands

```bash
# Generate missing/stale embeddings (bounded)
curl -X POST http://localhost:8000/api/embeddings/backfill \
  -H "Content-Type: application/json" -d '{"limit": 500}'

# Force regeneration after changing the model or text format
curl -X POST http://localhost:8000/api/embeddings/backfill \
  -H "Content-Type: application/json" -d '{"force": true}'

# Coverage and model metadata
curl http://localhost:8000/api/embeddings/status

# Regenerate one memory
curl -X POST "http://localhost:8000/api/embeddings/generate/mem_02K4F91?force=true"
```

If the model changes, old records remain readable but are reported as stale
because `model_name` no longer matches; run a forced backfill.

## 11. Testing

- 229 backend tests pass; no test downloads the real model.
- `tests/fakes.py` provides deterministic 5-dimensional embedding doubles and a
  stub Ollama client.
- `tests/conftest.py` disables embedding synchronization so API tests never load
  a model.
- Covered: text building, normalization, idempotence, dimensions, model
  failures, backfill/status, cosine edge cases, semantic retrieval with different
  wording, filters, archived exclusion, missing embeddings, temporal modes,
  ambiguity, answer fallback/refusal/Ollama prompt grounding, graph suggestions
  and all Phase 6 endpoints.
- Manual live checks ran the real 384-d model: backfill 29/29, the cross-wording
  Gitam question retrieved correctly, current/historical modes separated, the
  no-evidence refusal was exact, and the graph produced only `RELATED_TO`
  suggestions.

## 12. Known limitations

- NumPy search is in-process and bounded; suitable for the MVP, not a
  distributed vector store. `EmbeddingIndexManager` isolates the replaceable
  part.
- The index cache can lag a write by up to 30 seconds; a fresh process reads
  MongoDB immediately.
- MiniLM is small and English-oriented; domain-specific or multilingual quality
  would need a different local model and a forced backfill.
- Answers depend on the optional local Ollama model; without it the deterministic
  fallback is deliberately terse.
- No cross-encoder reranker, hybrid BM25, query expansion or chunking.
- Semantic graph suggestions are recomputed per request, not persisted or
  reviewed. They are visual hints, not facts.
- Embeddings for memories whose content changes outside the application (direct
  database writes) become stale until the next backfill.
