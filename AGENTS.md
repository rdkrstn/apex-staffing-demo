# AGENTS.md — Apex Staffing v2 sub-agent manifest

> This file is the **orchestration source of truth**. One entry per sub-agent that builds/verifies
> a part of the monorepo. Claude Code spawns each row via the Agent tool with its scope + skills
> + Graphify-scope encoded in the prompt. Full spec: `3-Prototype/apex-staffing-matching.md` in
> the vault. Project rules: `apex-staffing-CLAUDE.md` in the vault (read the **Overrides** section
> below — this stack pivots away from the locked CLAUDE.md on embeddings/rerank/LLM).

## Shared contract (all agents build against this — interfaces are frozen)

- **Qdrant** collection `candidate_signals`: vector size **1536** (`text-embedding-3-small`), distance `Cosine`,
  payload `{candidate_id, source, raw_text, embedded_at}`. Collection created at startup if missing.
- **Redis Stream** `signals`: message JSON `{candidate_id, signal, source}`.
- **Postgres** schema: `candidates(candidate_id PK TEXT, name TEXT, role_target TEXT, created_at TIMESTAMPTZ)`,
  `signals(id BIGSERIAL PK, candidate_id TEXT FK, source TEXT, raw_text TEXT, created_at TIMESTAMPTZ)`.
- **ingest** `POST /webhook {candidate_id, signal, source?}` → `202 {"status":"queued","stream_offset":"<id>-<seq>"}`.
- **candidate** `POST /candidates {candidate_id, name, role_target}` · `GET /candidates/{id}` → `{candidate_id, name, role_target, signals:[...]}` · `POST /candidates/{id}/signals {source, raw_text}`.
- **embedding** consumes `signals` stream → OpenAI `text-embedding-3-small` (base_url/key env-configurable, AIML fallback) → Qdrant upsert with payload.
- **match** `POST /search {query, limit}` → `[{candidate_id, name, score, evidence_quote}]`:
  embed query (OpenAI) → Qdrant top-K (~20) by payload `candidate_id` → **Cohere Rerank** over each candidate's concatenated signals → top-N → join name via candidate `GET /candidates/{id}` → `evidence_quote` = highest-scoring signal `raw_text`.
- **web** single page (3000): search box → `POST http://localhost:8000/search` → top-3 cards with evidence quotes.

## Ports (pinned — do not change)

ingest=8002 · embedding=8003 · candidate=8001 · match=8000 · qdrant=6333(REST)/6334(gRPC) · postgres=5432 · redis=6379 · web=3000.

## Overrides to apex-staffing-CLAUDE.md (authorized by the user, 2026-06-24)

The locked CLAUDE.md said local Ollama + bge-m3 + "$0 embeddings." This build does the opposite — record
the deviation in `docs/findings.md`, do not silently follow the old rules:

- **Rule #2 (bge-m3):** overridden → OpenAI `text-embedding-3-small`, 1536 dims, base_url/key env-configurable with **AIML API fallback**.
- **Rule #4 (Ollama on host):** overridden → no Ollama container; embeddings + rerank are outbound HTTPS.
- **Cost table ($0 embeddings):** overridden → per-token OpenAI + Cohere costs.
- **Rule #3 (no Sentry/Loki):** still honored — deferred. **Rule #6 token-efficiency, #7 ports, #8 env, #9 commits, #10 minimal deps:** still honored. Rule #10 deps expand to allow `openai` + `cohere` SDKs.
- **Scope:** the CLAUDE.md "STOP after ingest+embedding" is overridden → build all 4 services + web page.

## Sub-agent roster

| Agent | Type | skills.sh skill(s) (install via `npx skillsadd <owner/repo>`, then invoke) | Graphify scope | Port | Scope | Definition of done |
|---|---|---|---|---|---|---|
| `ingest` | Backend Architect | `tdd` (mattpocock/skills) | `services/ingest` | 8002 | `/webhook` validates + publishes to Redis Stream `signals` | pytest happy + 422; curl returns 202 with `stream_offset` |
| `embedding` | AI Engineer | `tdd` (mattpocock/skills) | `services/embedding` | 8003 | consume `signals` → OpenAI text-embedding-3-small (AIML fallback) → Qdrant upsert | stream consumed; 1536-dim vector present in Qdrant; tests mock OpenAI/Qdrant/Redis |
| `candidate` | Backend Architect | `supabase-postgres-best-practices` (supabase/agent-skills), `tdd` | `services/candidate` | 8001 | Postgres identity + dedup + audit; 3 endpoints | pytest; curl CRUD works; schema auto-created at startup |
| `match` | Backend Architect | `tdd` (mattpocock/skills) | `services/match` | 8000 | embed query → Qdrant top-K → Cohere Rerank → join candidate → evidence quote | `POST /search` returns evidence quotes + rerank score; tests mock OpenAI/Qdrant/Cohere |
| `web` | Frontend Developer | `shadcn` (shadcn/ui), `next-best-practices` (vercel-labs/next-skills), `frontend-design` (anthropics/skills), `web-design-guidelines` (vercel-labs/agent-skills) | `apps/web` | 3000 | search box → top-3 cards, calls `:8000/search` | page loads + renders top-3 from a mocked response |
| `e2e` | API Tester | `webapp-testing` (anthropics/skills) + local `verify` | repo root | — | curl + pytest smoke across the stack | 3-step curl ladder passes + pytest green |
| `docs` | Technical Writer | — | repo root (read-only queries) | — | MEMORY.md + technical docs + findings + per-service JSON | files written |

## Shared hard rules each agent MUST follow

1. **JSON logging** — copy `JsonFormatter`/`setup_logging` from CLAUDE.md rule 5 into each service's `logging_config.py`. No `print()`.
2. **Env via `.env`** — `pydantic-settings` `Settings` per service; never hardcode secrets/hosts.
3. **Minimal deps** — stdlib first. Allowed third-party: fastapi, uvicorn, pydantic, pydantic-settings, redis, qdrant-client, httpx, openai, cohere, (structlog optional). Nothing else without a reason.
4. **Tests mock externals** — OpenAI/Qdrant/Redis/Cohere/Postgres calls mocked via `pytest-httpx` / `unittest.mock` / test containers. Don't test the frameworks; test business logic. One happy + one error path per endpoint.
5. **Atomic commits** — `phase 1a: ingest service`, etc.
6. **Token efficiency** — no restating docstrings, no verbose errors, one-line pydantic models where clear.
7. **Graphify** — after your service code exists, run `graphify` scoped to your own dir (`services/<name>` or `apps/web`) → `<dir>/graphify-out/`. Use that graph for your own test/docs passes instead of re-reading raw files.

## How to run the stack

```bash
cp .env.example .env   # fill in OPENAI_API_KEY, COHERE_API_KEY, AIML_API_KEY (optional), OPENROUTER_API_KEY (optional)
docker compose up -d
docker compose ps      # all 7 healthy/running
```