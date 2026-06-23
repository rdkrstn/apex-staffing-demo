# Architecture — Apex Staffing MVP

Vector-based talent matching that embeds what people *said* about candidates. Four FastAPI microservices + a Next.js page, on Docker Compose. API-based embeddings/rerank (no local model server).

```
                       browser (:3000)
                            |
                            |  POST :8000/search {query, limit}
                            v
            +---------------------------+        embed query (OpenAI text-embedding-3-small)
            | match          :8000      |        -> Qdrant top-K (~20)
            | (FastAPI)                 |        -> group by candidate_id (max score + best evidence)
            +-----------+---------------+        -> Cohere Rerank (OpenRouter cohere/rerank-v3.5 fallback)
                        |                        -> join name via candidate GET
                        |   GET /candidates/{id}   -> evidence_quote = highest-scoring signal
                        v
            +---------------------------+
            | candidate      :8001      |        Postgres: candidates + signals (identity + raw text)
            | (FastAPI)                 |        ON CONFLICT upsert; FK-safe signal insert (1 txn)
            +---------------------------+
                        ^
                        | (seed / external webhooks)
                        |
            +---------------------------+        POST /webhook {candidate_id, signal, source}
            | ingest          :8002      |  202   -> XADD Redis stream `signals`
            | (FastAPI)                 |
            +-----------+---------------+
                        |
                        |  XADD signals
                        v
                   +-----------+   XREADGROUP group=embedding-workers, block=2000ms
                   |  redis    |
                   +-----------+
                        ^
                        |
            +---------------------------+        consume stream -> embed (OpenAI, AIML fallback)
            | embedding       :8003      |        -> upsert Qdrant candidate_signals (1536-d Cosine)
            | (FastAPI + async worker)   |        uuid5(candidate_id+signal) idempotent point ids
            +-----------+---------------+
                        |
                        |  upsert points
                        v
                   +-----------+
                   |  qdrant   |   collection candidate_signals, 1536 dims, Cosine
                   +-----------+
```

## Services

| Service | Port | Container | Responsibility |
|---|---|---|---|
| ingest | 8002 | apex-ingest | webhook -> Redis stream `signals` |
| embedding | 8003 | apex-embedding | stream -> OpenAI embed -> Qdrant upsert (async worker) |
| candidate | 8001 | apex-candidate | Postgres identity + signals; name join for match |
| match | 8000 | apex-match | embed query -> Qdrant top-K -> rerank -> name join -> evidence |
| web | 3000 | apex-web | Next.js 14 search page -> POST :8000/search |
| qdrant | 6333/6334 | apex-qdrant | vector DB |
| postgres | 5432 | apex-postgres | identity + raw signals |
| redis | 6379 | apex-redis | stream `signals` |

## Data contracts

- **Redis stream `signals`** — message `{candidate_id, signal, source}`. Consumer group `embedding-workers`.
- **Qdrant `candidate_signals`** — 1536 dims, Cosine. Payload `{candidate_id, source, raw_text, embedded_at}`. Point id = `uuid5(candidate_id + signal)` (idempotent).
- **Postgres** — `candidates(candidate_id PK, name, role_target, created_at)`, `signals(id PK, candidate_id FK, source, raw_text, created_at)`.
- **match /search** — request `{query, limit=3}`; response `[{candidate_id, name, score, evidence_quote}]`. `score` is the rerank relevance_score; `evidence_quote` is the highest-Qdrant-score signal of the winning candidate.

## Request flow (write path)

`POST :8002/webhook` -> ingest `XADD signals` -> embedding worker `XREADGROUP` -> `embed_one(signal)` (OpenAI, AIML fallback) -> `qdrant.upsert(point)` + `candidate POST /signals` (seed also writes identity/signals to Postgres).

## Request flow (read path)

`POST :8000/search` -> `embed_one(query)` -> `qdrant.search(vector, limit=SEARCH_TOP_K=20)` -> group points by `candidate_id` (max score + best evidence signal) -> `rerank(query, candidate_docs, top_n=limit)` (Cohere, OpenRouter `cohere/rerank-v3.5` fallback) -> for each reranked candidate, `GET candidate:8001/candidates/{id}` for the name -> return top-`limit` with evidence.

## Stack notes

- **Embeddings:** OpenAI `text-embedding-3-small`, 1536 dims. `OPENAI_EMBEDDING_BASE_URL` env-configurable; AIML API is the fallback gateway (`AIML_BASE_URL`). No Ollama, no bge-m3 (CLAUDE.md rules #2/#4 overridden by user direction; see `findings.md`).
- **Rerank:** Cohere Rerank primary; OpenRouter `cohere/rerank-v3.5` fallback (a true rerank model, not a cosine approximation — user constraint). `packages/db/rerank.py` tries Cohere (if `COHERE_API_KEY`), falls back to OpenRouter (if `OPENROUTER_API_KEY`).
- **LLM gateways:** OpenRouter + AIML keys are provisioned in `.env` but **no LLM call is in the MVP core search path** — embeddings + rerank only.
- **Logging:** JSON structured logging in every service (`packages/db/logging_config.py`), per CLAUDE.md rule 5.
- **No** Sentry/LangSmith/Loki (rule 3 held).

## Token efficiency

Graphify graphs (no-LLM extraction pass, token cost 0/0):
- per-service: `services/{ingest,embedding,candidate,match}/graphify-out/`
- repo-level: `graphify-out/` — 422 nodes, 535 edges, 52 communities.

Cross-service questions resolve via `graphify query "..."` against `graph.json` instead of re-reading raw files. Built from commit `60f3e984`; run `graphify update .` after code changes (no API cost).