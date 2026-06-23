# Apex Staffing — Vector-Based Talent Matching MVP

Embeds what people *said* about candidates and ranks candidates by semantic relevance to a staffing query, returning the exact signal text as evidence.

Four FastAPI microservices + a Next.js search page, on Docker Compose. API-based embeddings/rerank (OpenAI + Cohere via OpenRouter) — no local model server.

## Quick start

```bash
cd 6-Projects/apex-staffing

# 1. secrets (gitignored) — copy template and fill keys
cp .env.example .env
#   required for the full search path:
#     OPENAI_API_KEY            (embeddings — primary)
#     OPENROUTER_API_KEY        (rerank fallback: cohere/rerank-v3.5)
#   optional:
#     AIML_API_KEY              (embeddings fallback)
#     COHERE_API_KEY            (rerank primary; if empty, OpenRouter is used)

# 2. build + run the stack (8 containers)
docker compose up -d --build
docker compose ps          # all up; postgres + redis healthy

# 3. seed 12 candidates + 36 signals through the pipeline
.venv/Scripts/python.exe scripts/seed.py    # -> "seeded 12 candidates, 36 signals"
# wait ~45s for the embedding worker to drain the stream (or poll the Qdrant count below)

# 4. search
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query":"top closer who handles difficult CFOs","limit":3}'
# -> [{"candidate_id":"marcus-001","name":"Marcus Rivera","score":0.529,
#      "evidence_quote":"Closed the Q3 deal despite procurement pushback. Handles difficult CFOs like water off a duck."}, ...]

# 5. web UI
open http://localhost:3000
```

## Verify the pipeline landed vectors

```bash
# 36 points expected after seed + worker drain
curl -s -X POST http://localhost:6333/collections/candidate_signals/points/count \
  -H "Content-Type: application/json" -d '{"exact": true}'
```

## Run the unit tests

```bash
.venv/Scripts/python.exe -m pytest -q     # 30/30 green (externals mocked)
```

## Services & ports

| Service | Port | Endpoint(s) |
|---|---|---|
| ingest | 8002 | `POST /webhook`, `GET /health` |
| embedding | 8003 | `GET /health` (async worker consumes the stream) |
| candidate | 8001 | `POST /candidates`, `GET /candidates/{id}`, `POST /candidates/{id}/signals`, `GET /health` |
| match | 8000 | `POST /search`, `GET /health` |
| web | 3000 | `GET /` |
| qdrant | 6333 | vector DB |
| postgres | 5432 | identity + raw signals |
| redis | 6379 | stream `signals` |

## Layout

```
apex-staffing/
  AGENTS.md              sub-agent manifest (orchestration source of truth)
  docker-compose.yml     8 services
  Dockerfile.service     shared Python 3.11-slim base for the 4 FastAPI services
  requirements.service.txt
  .env / .env.example     secrets / template (.env is gitignored)
  packages/db/           settings, logging_config, embeddings, rerank, qdrant_client, postgres, redis
  services/{ingest,embedding,candidate,match}/   main.py, router.py, models.py, tests/, graphify-out/
  apps/web/              Next.js 14 standalone
  data/seed/candidates.json   12 synthetic candidates x 3 signals
  scripts/seed.py        POSTs candidates + signals through the stack
  graphify-out/          repo-level code graph (422 nodes)
  docs/                  this README, architecture.md, findings.md, summaries/*.json
  MEMORY.md              session handoff / resume
```

## Docs

- `docs/architecture.md` — request flows, data contracts, stack notes.
- `docs/findings.md` — what broke / what worked / what happened (honest log, incl. CLAUDE.md overrides).
- `docs/summaries/*.json` — one structured summary per service.

## Token efficiency

Graphify graphs are committed (per-service + repo-level). Query the graph instead of re-reading raw files:

```bash
graphify query "How does a signal from ingest reach the match search endpoint?"
graphify update .        # rebuild after code changes — no LLM, no API cost
```

## Notes / caveats

- `COHERE_API_KEY` may be left empty — the OpenRouter `cohere/rerank-v3.5` fallback handles rerank.
- The OpenRouter key must be valid (a dead key returns `401 User not found` and surfaces as a 500 on `/search`). See `docs/findings.md` §1.
- next 14.2.15 has an npm advisory; bump to 14.2.33+ when convenient.
- Playwright on :3000 was stretch, not the gate; the page loads (200) but has no automated browser test.