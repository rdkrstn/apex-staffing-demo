# MEMORY — Apex Staffing MVP (session handoff / resume)

Last updated 2026-06-24. Read this first if you're picking the work up mid-stream or after a context reset.

## Status: DONE (all 4 phases shipped + committed)

- **Phase 0** scaffold + AGENTS.md + skills — committed `ee36e6b`
- **Phase 1a–1f** ingest / embedding / candidate / match / web — committed `5e253d5`..`b42696f`
- **Phase 2** E2E smoke passes (curl ladder + pytest 30/30 + web 200) — committed `60f3e98`
- **Phase 3** repo-level graphify graph (422 nodes, 535 edges, 52 communities) — committed `5c618b7`
- **Phase 4** docs + this file + findings + per-service JSON — being committed now

## What this is

Vector-based talent matching MVP. 4 FastAPI microservices (ingest/embedding/candidate/match) + a Next.js page, on Docker Compose (8 containers). API-based embeddings (OpenAI text-embedding-3-small, 1536 dims, AIML fallback) + rerank (Cohere primary, OpenRouter cohere/rerank-v3.5 fallback). No Ollama / no bge-m3 — user pivoted off the locked CLAUDE.md stack; the override is recorded in `docs/findings.md`.

## Exact resume commands (stack is currently running)

```bash
cd "C:/Users/red/Documents/jd-sys/[vault]/6-Projects/apex-staffing"

# if containers are down:
docker compose up -d
docker compose ps                  # expect 8 up; postgres + redis healthy

# health check all services
for p in 8001 8002 8003 8000; do curl -s http://localhost:$p/health; echo; done

# re-seed (idempotent — uuid5 point ids + ON CONFLICT upsert)
.venv/Scripts/python.exe scripts/seed.py

# poll until 36 vectors landed (embedding worker drains the stream ~1.1s/signal)
curl -s -X POST http://localhost:6333/collections/candidate_signals/points/count \
  -H "Content-Type: application/json" -d '{"exact": true}'

# search
curl -X POST http://localhost:8000/search -H "Content-Type: application/json" \
  -d '{"query":"top closer who handles difficult CFOs","limit":3}'

# tests
.venv/Scripts/python.exe -m pytest -q   # 30/30 green

# web
open http://localhost:3000
```

## Gotchas (read these before debugging)

1. **Rerank needs a valid OpenRouter key.** `COHERE_API_KEY` is empty in `.env` (fine — fallback works), but `OPENROUTER_API_KEY` must be valid. A dead key returns `401 "User not found"` from OpenRouter and surfaces as a 500 on `/search`. We hit this once; the user pasted a fresh key and recreated `apex-match` (`docker compose up -d match` picks up the new `env_file`). If `/search` 500s, test the key directly: `curl -X POST https://openrouter.ai/api/v1/rerank -H "Authorization: Bearer $OPENROUTER_API_KEY" ...` before touching code.
2. **Qdrant has NO healthcheck** in `docker-compose.yml` (the image ships no curl/wget). embedding/match `depends_on: qdrant: service_started` + `restart: unless-stopped`. Do NOT re-add a curl healthcheck — it will block startup again.
3. **`.env` is gitignored.** Never commit it. Keys are secrets — show char counts, not values.
4. **PYTHONPATH** — host pytest needs the repo root on `sys.path`; the repo-root `conftest.py` handles it. Inside containers `PYTHONPATH=/app`.
5. **skills installed in `.claude/skills/` are not invokable via the Skill tool in sub-agents** spawned mid-session (session skill list is fixed at start). Sub-agents applied the principles manually. Don't waste time trying to invoke them in fresh sub-agents.
6. **AIML API has no `/rerank`** endpoint (404). It's an embeddings/chat fallback only.

## Repo facts

- Location: `C:/Users/red/Documents/jd-sys/[vault]/6-Projects/apex-staffing` (its own nested git repo; added to the vault's `.gitignore`).
- Ports: ingest 8002, embedding 8003, candidate 8001, match 8000, web 3000, qdrant 6333/6334, postgres 5432, redis 6379.
- Qdrant collection `candidate_signals`: 1536 dims, Cosine. Point id = `uuid5(candidate_id + signal)` (idempotent).
- Redis stream `signals`, consumer group `embedding-workers`.
- Test totals: ingest 6, embedding 9, candidate 9, match 6 = 30.
- Graphify: per-service `services/*/graphify-out/` + repo-level `graphify-out/` (422 nodes, built from `60f3e984`). `graphify update .` rebuilds with no LLM cost.

## What's left (open items, non-blocking)

- Set `COHERE_API_KEY` to remove the OpenRouter dependency for rerank (optional).
- Bump next 14.2.15 -> 14.2.33+ (npm advisory; non-blocking).
- Add a Playwright browser test for :3000 (was stretch, not the gate).
- Consider a `/health` that probes rerank with a 1-doc noop so dead keys surface before first search.

## Pointers

- Orchestration manifest: `AGENTS.md`
- Architecture: `docs/architecture.md`
- What broke / worked: `docs/findings.md`
- Per-service structured JSON: `docs/summaries/{ingest,embedding,candidate,match,web}.json`
- Spec (source): `C:/Users/red/Documents/jd-sys/[vault]/3-Prototype/apex-staffing-matching.md` (per the original request; may have moved — search the vault for `apex-staffing-matching.md`).