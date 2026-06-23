# Findings — Apex Staffing MVP

What broke, what happened, what worked. Aggregated from every service + the live E2E run on 2026-06-24. Honest log, not a victory lap.

## Stack pivots (overrides of the locked CLAUDE.md — recorded, not silent)

The `apex-staffing-CLAUDE.md` locked a local-free stack (Ollama + bge-m3, $0 embeddings). The user directed an API-based pivot. These overrides were authorized and are flagged here so the deviation is visible:

| CLAUDE.md rule | Locked value | Pivot (this build) | Why |
|---|---|---|---|
| #2 embeddings | bge-m3 / Ollama | OpenAI `text-embedding-3-small` (1536 dims) + AIML fallback | user direction |
| #4 runtime | Ollama on host | outbound HTTPS to OpenAI/Cohere/OpenRouter; no Ollama container | user direction |
| cost table | $0 local embeddings | per-token OpenAI/Cohere/OpenRouter costs | follows from #2/#4 |
| rerank | (not in locked spec) | Cohere Rerank primary, OpenRouter `cohere/rerank-v3.5` fallback | user direction |

Rule 10 dep list expanded to include `openai` (embeddings client, OpenAI-compatible) and `cohere` (rerank). No Sentry/LangSmith/Loki (rule 3) — held.

## What broke

### 1. Rerank 500 — invalid OpenRouter key (the big one)
- **Symptom:** `POST /search` returned `Internal Server Error`; match logs showed `RerankError: rerank failed: openrouter: Client error '401 Unauthorized' for url 'https://openrouter.ai/api/v1/rerank'`.
- **Root cause:** `COHERE_API_KEY` was empty in `.env`, so rerank fell back to OpenRouter. The first OpenRouter key in `.env` (correct format `sk-or-v1-…`, 73 chars) was dead — a direct `curl` to `https://openrouter.ai/api/v1/rerank` returned `{"error":{"message":"User not found.","code":401}}`. OpenRouter's `/rerank` + `cohere/rerank-v3.5` is real and our request/response shape is correct (`results[].index` + `relevance_score`); the failure was purely an invalid credential.
- **Fix:** user pasted a valid OpenRouter key into `.env`; `docker compose up -d match` recreated the container to pick up `env_file`; search then returned 200 with correct ranked evidence.
- **Lesson:** an invalid key looks identical to a wrong endpoint from inside the app. Always test the credential directly against the provider before debugging code. A future healthcheck could probe rerank with a 1-doc noop so a dead key surfaces at `/health`, not at first search.

### 2. Qdrant healthcheck blocked embedding + match
- **Symptom:** `apex-embedding` / `apex-match` never started; `docker compose ps` showed them restarting.
- **Root cause:** the qdrant compose healthcheck was `curl -f http://localhost:6333/healthz`, but `qdrant/qdrant:v1.12.4` ships **no curl and no wget** — the healthcheck command failed every interval, qdrant stayed "unhealthy", and `depends_on: { condition: service_healthy }` on embedding/match never resolved.
- **Fix:** removed the qdrant healthcheck; changed embedding/match qdrant `depends_on` to `service_started` + `restart: unless-stopped`. The brief startup race is absorbed by restart. All 8 containers now up.
- **Lesson:** images for data stores often omit shell utilities. Don't assume `curl` exists inside a container you don't control; use the native protocol or a minimal healthcheck binary.

### 3. skillsadd CLI broken
- **Symptom:** `npx skillsadd ...` failed with "Failed to fetch skills list from skills.ws" (deprecated/broken).
- **Fix:** sparse-cloned skill dirs directly from GitHub repos (anthropics/skills, mattpocock/skills) into `.claude/skills/`.
- **Caveat:** skills installed mid-session are NOT invokable via the Skill tool in spawned sub-agents (the session skill list is fixed at session start). Sub-agents applied skill principles (e.g. red-green-refactor) manually. This is a finding, not a failure — the principles still guided the work.

### 4. Local pytest couldn't import `packages.db`
- **Symptom:** `ModuleNotFoundError: No module named 'packages.db'` when running pytest on the host (PYTHONPATH=/app is only set inside the container).
- **Fix:** repo-root `conftest.py` inserts the repo root into `sys.path`; centralized via `pyproject.toml` (`testpaths=["services"]`).

### 5. AIML API has no /rerank
- **Symptom:** probe `POST https://api.aimlapi.com/v1/rerank` -> 404 `Cannot POST /v1/rerank`.
- **Conclusion:** AIML is an embeddings/chat fallback only; it cannot serve as a rerank fallback. Documented so nobody tries it again.

## What worked

- **The pipeline is genuinely end-to-end.** Seed (12 candidates + 36 signals) -> ingest webhooks -> Redis stream -> embedding worker (live OpenAI, ~1.1-3.5s/signal, JSON-logged) -> 36 vectors in Qdrant `candidate_signals` -> `/search` returns ranked candidates with the *exact* signal text as evidence. Two queries, both semantically correct.
- **Injectable ranker.** `run_search(query, limit, *, qdrant, embed_fn, rerank_fn, http_client)` is pure — every external is a parameter. This made 6 unit tests trivial to mock and kept the router thin. The same function runs in tests (mocked) and live (real OpenAI/Qdrant/OpenRouter) with no code forks.
- **Cohere -> OpenRouter rerank fallback = a real model, not cosine.** When `COHERE_API_KEY` is empty, rerank falls back to OpenRouter `cohere/rerank-v3.5` (a true rerank). This honors the user's explicit "no cosine fallback" constraint while keeping the service functional with a single key.
- **Idempotent embedding.** `uuid5(candidate_id + signal)` point ids mean stream re-delivery upserts instead of duplicating. BUSYGROUP (group already exists) is handled, so container restarts don't crash the worker.
- **Graceful candidate-name degradation.** If the candidate service is down, match returns `name=""` instead of dropping the result — search stays useful during partial outages.
- **JSON structured logging everywhere** (CLAUDE.md rule 5). `_EXTRA_KEYS` carries `candidate_id, query, duration_ms, error, stream_offset, hits, source`. Logs are greppable and machine-parseable.
- **Graphify token efficiency.** Per-service `graphify-out/` from phase 1 + repo-level graph (422 nodes, 535 edges, 52 communities, **token cost 0/0** via the no-LLM `graphify update .` pass). Cross-service questions ("how does ingest's signal reach match's search?") resolve against `graph.json` via BFS, not raw-file re-reads. Built from commit `60f3e984`.
- **Atomic phase commits.** Git log reads: phase 0 -> 1a..1f -> 2 -> 3, one concern per commit.

## What happened (sequence of the live run)

1. `docker compose up -d` — 8 containers (after the healthcheck fix).
2. All `/health` endpoints 200; qdrant `candidate_signals` collection auto-created by embedding at startup.
3. `python scripts/seed.py` — "seeded 12 candidates, 36 signals".
4. Polled Qdrant `points/count` — climbed 5 -> 36 as the embedding worker drained the stream (~1.1s/signal).
5. First `/search` — 500 (dead OpenRouter key).
6. Direct `curl` to OpenRouter — 401 "User not found" confirmed credential, not code, issue.
7. Probed AIML `/rerank` — 404 (not a rerank provider).
8. User pasted a valid OpenRouter key; recreated `apex-match`.
9. `/search` — 200: Marcus Rivera 0.529 ("...Handles difficult CFOs like water off a duck."), Kai Tanaka 0.069, Lena Okafor 0.065.
10. Second `/search` — 200: Dev Patel / Marcus Rivera / Raj Sundaram.
11. `pytest` — 30/30 green.
12. `:3000` — 200, correct title.

## Open items / next time

- `COHERE_API_KEY` still empty — fine (OpenRouter fallback works), but setting it removes the OpenRouter dependency for rerank.
- next 14.2.15 has an npm advisory — bump to 14.2.33+ when convenient (non-blocking).
- Playwright on :3000 was stretch, not run. The page loads and returns 200; a real browser assertion of the cards is left as a follow-up.
- A `/health` that probes rerank with a 1-doc noop would surface dead keys before the first search.