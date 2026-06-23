# Graph Report - apex-staffing  (2026-06-24)

## Corpus Check
- 79 files · ~26,089 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 422 nodes · 535 edges · 52 communities (36 shown, 16 thin omitted)
- Extraction: 100% EXTRACTED · 0% INFERRED · 0% AMBIGUOUS · INFERRED: 1 edges (avg confidence: 0.5)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `60f3e984`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- [[_COMMUNITY_Community 0|Community 0]]
- [[_COMMUNITY_Community 1|Community 1]]
- [[_COMMUNITY_Community 2|Community 2]]
- [[_COMMUNITY_Community 3|Community 3]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 5|Community 5]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Community 8|Community 8]]
- [[_COMMUNITY_Community 9|Community 9]]
- [[_COMMUNITY_Community 10|Community 10]]
- [[_COMMUNITY_Community 11|Community 11]]
- [[_COMMUNITY_Community 12|Community 12]]
- [[_COMMUNITY_Community 13|Community 13]]
- [[_COMMUNITY_Community 14|Community 14]]
- [[_COMMUNITY_Community 15|Community 15]]
- [[_COMMUNITY_Community 16|Community 16]]
- [[_COMMUNITY_Community 17|Community 17]]
- [[_COMMUNITY_Community 18|Community 18]]
- [[_COMMUNITY_Community 19|Community 19]]
- [[_COMMUNITY_Community 20|Community 20]]
- [[_COMMUNITY_Community 21|Community 21]]
- [[_COMMUNITY_Community 22|Community 22]]
- [[_COMMUNITY_Community 23|Community 23]]
- [[_COMMUNITY_Community 24|Community 24]]
- [[_COMMUNITY_Community 25|Community 25]]
- [[_COMMUNITY_Community 26|Community 26]]
- [[_COMMUNITY_Community 27|Community 27]]
- [[_COMMUNITY_Community 28|Community 28]]
- [[_COMMUNITY_Community 29|Community 29]]
- [[_COMMUNITY_Community 30|Community 30]]
- [[_COMMUNITY_Community 32|Community 32]]
- [[_COMMUNITY_Community 33|Community 33]]
- [[_COMMUNITY_Community 34|Community 34]]
- [[_COMMUNITY_Community 35|Community 35]]
- [[_COMMUNITY_Community 36|Community 36]]
- [[_COMMUNITY_Community 37|Community 37]]
- [[_COMMUNITY_Community 38|Community 38]]
- [[_COMMUNITY_Community 39|Community 39]]

## God Nodes (most connected - your core abstractions)
1. `compilerOptions` - 16 edges
2. `run_search()` - 14 edges
3. `What You Must Do When Invoked` - 12 edges
4. `process_message()` - 11 edges
5. `worker_loop()` - 11 edges
6. `make_fake_connect()` - 10 edges
7. `/graphify` - 10 edges
8. `setup_logging()` - 9 edges
9. `get_qdrant()` - 9 edges
10. `_FakeHttp` - 9 edges

## Surprising Connections (you probably didn't know these)
- `get_candidate()` --calls--> `connect()`  [EXTRACTED]
  services/candidate/repository.py → packages/db/postgres.py
- `search()` --calls--> `get_qdrant()`  [EXTRACTED]
  services/match/router.py → packages/db/qdrant_client.py
- `webhook()` --calls--> `get_redis()`  [EXTRACTED]
  services/ingest/router.py → packages/db/redis_client.py
- `_QdrantLike` --uses--> `Settings`  [INFERRED]
  services/match/ranker.py → packages/db/settings.py
- `add_signal()` --calls--> `connect()`  [EXTRACTED]
  services/candidate/repository.py → packages/db/postgres.py

## Import Cycles
- None detected.

## Communities (52 total, 16 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.11
Nodes (26): Any, BaseSettings, Client, Settings, _fetch_name(), _QdrantLike, Pure search-rank pipeline: embed -> Qdrant search -> group -> Cohere rerank -> n, GET {candidate_url}/candidates/{id} -> name. On any error, return '' and log. (+18 more)

### Community 1 - "Community 1"
Cohesion: 0.09
Nodes (25): client(), FakeCursor, make_fake_connect(), TDD red-green-refactor for the candidate service endpoints.  Postgres is mocked, Missing candidate_id -> pydantic 422; no SQL executed., Found candidate -> 200 with candidate fields + ordered signals list., No candidate row -> 404; list_signals never reached., Candidate exists -> insert signal -> 201 {"id": <bigint>}. (+17 more)

### Community 2 - "Community 2"
Cohesion: 0.12
Nodes (23): BaseModel, CandidateDetailResponse, CandidateResponse, CandidateUpsertRequest, Pydantic v2 request/response models for the candidate service., SignalOut, SignalRequest, SignalResponse (+15 more)

### Community 3 - "Community 3"
Cohesion: 0.11
Nodes (24): Pydantic v2 model for a signal message read from the Redis `signals` stream., SignalMessage, _decode_field(), _point_id(), process_batch(), process_message(), Stream consumer: Redis XREADGROUP -> embed_one -> Qdrant upsert -> XACK.  The wo, One XREADGROUP cycle: read up to COUNT messages, embed+upsert+ack each. Returns (+16 more)

### Community 4 - "Community 4"
Cohesion: 0.08
Nodes (25): dependencies, class-variance-authority, clsx, lucide-react, next, react, react-dom, tailwind-merge (+17 more)

### Community 5 - "Community 5"
Cohesion: 0.08
Nodes (24): For /graphify add and --watch, For /graphify query, For the commit hook and native CLAUDE.md integration, For --update and --cluster-only, /graphify, Honesty Rules, Interpreter guard for subcommands, Part A - Structural extraction for code files (+16 more)

### Community 6 - "Community 6"
Cohesion: 0.12
Nodes (15): lifespan(), FastAPI app for the candidate service (port 8001).  On startup the shared `init_, add_signal(), get_candidate(), list_signals(), Postgres persistence layer for candidates and signals.  All SQL is parameterized, Idempotent insert-or-update. Returns (candidate_id, name, role_target, was_inser, Insert a signal row in the same transaction as the candidate existence check. (+7 more)

### Community 7 - "Community 7"
Cohesion: 0.13
Nodes (18): embed(), _embed_batch(), embed_one(), EmbeddingsError, Embed a batch of texts with text-embedding-3-small. Tries OpenAI, falls back to, _cohere_rerank(), _openrouter_rerank(), Rerank documents for a query. Returns list of {index, relevance_score} (score de (+10 more)

### Community 8 - "Community 8"
Cohesion: 0.17
Nodes (14): formatScore(), MatchResult, ResultCard(), Status, cn(), Button, ButtonProps, buttonVariants (+6 more)

### Community 9 - "Community 9"
Cohesion: 0.17
Nodes (15): ensure_collection(), get_qdrant(), Create the candidate_signals collection if it doesn't exist (idempotent)., get_redis(), lifespan(), FastAPI app for the embedding service (port 8003).  On startup: ensure Qdrant co, ensure_group(), Long-running consumer loop. Exits cleanly when stop_event is set or task is canc (+7 more)

### Community 10 - "Community 10"
Cohesion: 0.10
Nodes (19): compilerOptions, allowJs, esModuleInterop, incremental, isolatedModules, jsx, lib, module (+11 more)

### Community 11 - "Community 11"
Cohesion: 0.11
Nodes (15): Designing for Mockability, When to Mock, Refactor Candidates, 1. Planning, 2. Tracer Bullet, 3. Incremental Loop, 4. Refactor, Anti-Pattern: Horizontal Slices (+7 more)

### Community 12 - "Community 12"
Cohesion: 0.13
Nodes (13): TDD red-green-refactor for the ingest /webhook endpoint.  Tests mock `get_redis(, GET /health -> 200 {"status":"ok","service":"ingest"}., Valid signal -> 202 with stream_offset; xadd called with stream name + JSON cont, source is optional; omitted -> still queued with null source in the payload., Missing candidate_id -> pydantic 422., Empty signal string -> pydantic 422., Missing signal entirely -> pydantic 422., test_health_endpoint() (+5 more)

### Community 13 - "Community 13"
Cohesion: 0.22
Nodes (8): graphify reference: extra exports and benchmark, Step 6b - Wiki (only if --wiki flag), Step 7 - Neo4j export (only if --neo4j or --neo4j-push flag), Step 7a - FalkorDB export (only if --falkordb or --falkordb-push flag), Step 7b - SVG export (only if --svg flag), Step 7c - GraphML export (only if --graphml flag), Step 7d - MCP server (only if --mcp flag), Step 8 - Token reduction benchmark (only if total_words > 5000)

### Community 14 - "Community 14"
Cohesion: 0.25
Nodes (7): AGENTS.md — Apex Staffing v2 sub-agent manifest, How to run the stack, Overrides to apex-staffing-CLAUDE.md (authorized by the user, 2026-06-24), Ports (pinned — do not change), Shared contract (all agents build against this — interfaces are frozen), Shared hard rules each agent MUST follow, Sub-agent roster

### Community 15 - "Community 15"
Cohesion: 0.25
Nodes (7): Best Practices, Common Pitfall, Decision Tree: Choosing Your Approach, Example: Using with_server.py, Reconnaissance-Then-Action Pattern, Reference Files, Web Application Testing

### Community 16 - "Community 16"
Cohesion: 0.29
Nodes (6): Design principles, Frontend Design, Ground it in the subject, More on writing in design, Process: brainstorm, explore, plan, critique, build, critique again, Restraint and self-critique

### Community 17 - "Community 17"
Cohesion: 0.33
Nodes (5): For /graphify explain, For /graphify path, graphify reference: query, path, explain, Step 0 — Constrained query expansion (REQUIRED before traversal), Step 1 — Traversal

### Community 19 - "Community 19"
Cohesion: 0.50
Nodes (3): For /graphify add, For --watch, graphify reference: add a URL and watch a folder

### Community 20 - "Community 20"
Cohesion: 0.50
Nodes (3): For git commit hook, For native CLAUDE.md integration, graphify reference: commit hook and native CLAUDE.md integration

### Community 21 - "Community 21"
Cohesion: 0.50
Nodes (3): For --cluster-only, For --update (incremental re-extraction), graphify reference: incremental update and cluster-only

### Community 22 - "Community 22"
Cohesion: 0.67
Nodes (3): is_server_ready(), main(), Wait for server to be ready by polling the port.

### Community 23 - "Community 23"
Cohesion: 0.50
Nodes (3): TDD red-green-refactor for the embedding FastAPI app.  The lifespan touches real, GET /health -> 200 {"status":"ok","service":"embedding"}., test_health_endpoint()

## Knowledge Gaps
- **120 isolated node(s):** `metadata`, `viewport`, `MatchResult`, `Status`, `buttonVariants` (+115 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **16 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `run_search()` connect `Community 0` to `Community 7`?**
  _High betweenness centrality (0.032) - this node is a cross-community bridge._
- **Why does `setup_logging()` connect `Community 2` to `Community 9`, `Community 3`, `Community 6`, `Community 7`?**
  _High betweenness centrality (0.022) - this node is a cross-community bridge._
- **Why does `worker_loop()` connect `Community 9` to `Community 0`, `Community 3`?**
  _High betweenness centrality (0.013) - this node is a cross-community bridge._
- **What connects `Wait for server to be ready by polling the port.`, `metadata`, `viewport` to the rest of the system?**
  _186 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.10793650793650794 - nodes in this community are weakly interconnected._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.08505747126436781 - nodes in this community are weakly interconnected._
- **Should `Community 2` be split into smaller, more focused modules?**
  _Cohesion score 0.12315270935960591 - nodes in this community are weakly interconnected._