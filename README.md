# Apex Staffing — Demo

Vector-based talent matching: it embeds **what people said** about candidates *and* their **synthetic resumes**, then ranks candidates by semantic relevance to a staffing query — returning the exact signal text as evidence.

4 FastAPI microservices + a Next.js page, on Docker Compose. API-based embeddings (OpenAI `text-embedding-3-small`) and rerank (Cohere via OpenRouter fallback) — no local model server.

> **What you get out of the box:** seed 25 candidates (175 signals: 75 testimonials + 100 resume bullets), then search e.g. *"top closer who handles difficult CFOs"* and get back Marcus Rivera (0.529) with the quote *"…Handles difficult CFOs like water off a duck."*

---

## Prerequisites

- **Docker** 24+ with Compose v2 (`docker compose version`)
- **Node** 20+ and **Python** 3.11+ — only needed to run the seed script (`scripts/seed.py`) and host tests
- API keys (see `.env` below):
  - `OPENAI_API_KEY` — **required**, embeddings (query + signals)
  - `OPENROUTER_API_KEY` — **required** (unless `COHERE_API_KEY` set), rerank (`cohere/rerank-v3.5`)
  - `AIML_API_KEY` — *optional*, embeddings fallback
  - `COHERE_API_KEY` — *optional*, rerank primary (if empty, OpenRouter is used)

> ⚠️ The OpenRouter key must be **valid**. A dead key returns `401 "User not found"` from OpenRouter and surfaces as a `500` on `/search`. See **Troubleshooting** below.

---

## 1. Configure secrets

`.env` is **gitignored** and never committed. Copy the template and fill in keys:

```bash
cp .env.example .env
# edit .env:
#   OPENAI_API_KEY=sk-...
#   OPENROUTER_API_KEY=sk-or-v1-...
#   (AIML_API_KEY and COHERE_API_KEY optional)
```

Only show key *lengths*, never values, when sharing. The committed `.env.example` is the empty template.

---

## 2. Build & run the stack

```bash
docker compose up -d --build
docker compose ps          # expect 8 containers; postgres + redis "healthy"
```

Services and ports:

| Service | Port | Purpose |
|---|---|---|
| match | 8000 | `POST /search` — the pipeline |
| candidate | 8001 | Postgres identity + signals |
| ingest | 8002 | `POST /webhook` → Redis stream |
| embedding | 8003 | async worker: stream → OpenAI → Qdrant |
| web | 3000 | Next.js search UI (proxies to match) |
| qdrant | 6333 | vector DB (`candidate_signals`, 1536-d Cosine) |
| postgres | 5432 | identity + raw signals |
| redis | 6379 | stream `signals` |

Health-check everything:

```bash
for p in 8001 8002 8003 8000; do curl -s http://localhost:$p/health; echo; done
# -> {"status":"ok","service":"candidate"} ... etc.
```

---

## 3. Seed the corpus

From the repo root (create a venv once: `python -m venv .venv && .venv/Scripts/python -m pip install httpx`):

```bash
.venv/Scripts/python -m pip install httpx     # one-time (Windows); on macOS/linux use .venv/bin/python
.venv/Scripts/python scripts/seed.py
# -> seeded 25 candidates, 75 testimonial signals, 100 resume signals
```

The seed POSTs candidates to `:8001` and signals to `:8002`; the embedding worker drains the Redis stream (~1 signal/sec) and upserts vectors into Qdrant. **Wait ~3 minutes** for all 175 to embed, or poll:

```bash
# expect 175 once the worker finishes
curl -s -X POST http://localhost:6333/collections/candidate_signals/points/count \
  -H "Content-Type: application/json" -d '{"exact": true}'
```

Re-running `seed.py` is **safe and idempotent**: candidate upsert is `ON CONFLICT`, and Qdrant point ids are `uuid5(candidate_id + signal_text)`, so duplicates overwrite rather than multiply.

---

## 4. Search

### From the browser (UI)
Open **http://localhost:3000**, type a role description, submit. Top-3 candidate cards render with name, rerank score, and the evidence quote.

### From the terminal (CLI)
```bash
curl -X POST http://localhost:8000/search \
  -H "Content-Type: application/json" \
  -d '{"query":"top closer who handles difficult CFOs","limit":3}'
```

Example responses (query → top result):

| Query | Top result | Score | Evidence |
|---|---|---|---|
| *"top closer who handles difficult CFOs"* | Marcus Rivera | 0.529 | "Closed the Q3 deal… Handles difficult CFOs like water off a duck." |
| *"PhD NLP retrieval LLM evals production"* | Dr. Nathan Cole | 0.877 | "ML Engineer — PhD NLP, 5 yrs retrieval and LLM evals in production." (resume) |
| *"SRE who reduced pager noise with kubernetes"* | Diego Montero | 0.741 | "Site Reliability Engineer — 10 yrs. k8s, Terraform, Datadog." (resume) |

The `source` field in the evidence comes from the Qdrant payload — `seed` (testimonial) or `resume` (synthetic resume bullet).

### Pipeline under the hood
`embed query (OpenAI)` → `Qdrant top-K (~20)` → `group by candidate` → **Cohere Rerank (OpenRouter `cohere/rerank-v3.5` fallback)** → `join name via candidate GET` → `evidence_quote = highest-scoring signal`.

---

## 5. Run the unit tests

```bash
.venv/Scripts/python -m pytest -q      # 30/30 green (externals mocked)
```
Per-service: ingest 6, embedding 9, candidate 9, match 6.

---

## Verification ladder (proves the whole thing end-to-end)

```bash
# 1. seed
.venv/Scripts/python scripts/seed.py

# 2. wait for 175 vectors
curl -s -X POST http://localhost:6333/collections/candidate_signals/points/count \
  -H "Content-Type: application/json" -d '{"exact": true}'

# 3. search (via match directly)
curl -X POST http://localhost:8000/search -H "Content-Type: application/json" \
  -d '{"query":"top closer who handles difficult CFOs","limit":3}'

# 4. search (via the web proxy — same-origin, no CORS)
curl -X POST http://localhost:3000/api/search -H "Content-Type: application/json" \
  -d '{"query":"senior python backend","limit":3}'

# 5. tests
.venv/Scripts/python -m pytest -q
```

---

## Troubleshooting

**`/search` returns `500` with `RerankError ... openrouter: 401 Unauthorized`**
Your `OPENROUTER_API_KEY` is invalid/expired (OpenRouter returns `"User not found"`). Test it directly:
```bash
KEY=$(grep '^OPENROUTER_API_KEY=' .env | cut -d= -f2-)
curl -X POST https://openrouter.ai/api/v1/rerank \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"model":"cohere/rerank-v3.5","query":"x","documents":["a","b"],"top_n":2}'
```
Fix the key in `.env`, then `docker compose up -d match` to reload `env_file`. (Setting `COHERE_API_KEY` removes the OpenRouter dependency entirely.)

**Qdrant / embedding never starts**
Don't add a curl-based healthcheck to qdrant — `qdrant/qdrant` ships no `curl`/`wget`. The compose intentionally uses `depends_on: service_started` + `restart: unless-stopped`. Leave it.

**CORS errors from the browser**
Already fixed — the page calls same-origin `/api/search`, which the Next server proxies to match server-to-server. If you reintroduced a direct browser fetch to `:8000`, revert to `/api/search`.

**Qdrant count stuck below expected**
The embedding worker embeds ~1 signal/sec. Give it time, or check the worker is alive: `docker logs apex-embedding --tail 20` (look for `"embedded signal"` JSON lines).

**`ModuleNotFoundError: packages.db` running pytest on host**
The repo-root `conftest.py` inserts the repo root into `sys.path`. Run pytest from the repo root. (Inside containers `PYTHONPATH=/app`.)

---

## Teardown / reset

```bash
docker compose down               # stop + remove containers (keeps volumes)
docker compose down -v            # also wipes qdrant/postgres/redis data — full reset
docker compose up -d --build      # rebuild from scratch
```

To re-seed a wiped store, just run `scripts/seed.py` again.

---

## Layout

```
apex-staffing/
├── README.md                      ← you are here (testing runbook)
├── AGENTS.md                      sub-agent manifest (build orchestration)
├── docker-compose.yml             8 services
├── Dockerfile.service             shared Python 3.11-slim base (4 FastAPI svcs)
├── requirements.service.txt
├── .env.example                   secret template (copy to .env)
├── packages/db/                   settings, logging, embeddings, rerank, qdrant/postgres/redis clients
├── services/{ingest,embedding,candidate,match}/   service code + tests + per-service graphify-out/
├── apps/web/                      Next.js 14 (page + /api/search proxy)
├── data/seed/
│   ├── candidates.json            25 candidates × 3 testimonial signals
│   └── resumes.json               25 candidates × ~4 resume bullets (source="resume")
├── scripts/seed.py                POSTs candidates + testimonials + resumes
├── graphify-out/                  repo-level code graph (422 nodes)
├── MEMORY.md                      session handoff / resume notes
└── docs/
    ├── architecture.md            request flows, data contracts, stack notes
    ├── findings.md                what broke / worked (incl. CLAUDE.md overrides)
    ├── README.md                  quick start (compact)
    └── summaries/*.json           one structured JSON per service
```

## Token efficiency (Graphify)

A code graph is committed (per-service + repo-level). Query it instead of re-reading raw files:

```bash
graphify query "How does a signal from ingest reach the match search endpoint?"
graphify update .        # rebuild after code changes — no LLM, no API cost
```

## Notes

- `COHERE_API_KEY` may stay empty — the OpenRouter `cohere/rerank-v3.5` fallback handles rerank.
- `next@14.2.15` has an npm advisory; bump to `14.2.33+` when convenient (non-blocking).
- Em-dashes (`—`) in resume bullets are stored as correct UTF-8; some Windows consoles render them as `â€"` — that's a display artifact, not a data problem.