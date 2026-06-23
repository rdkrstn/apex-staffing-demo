# Graph Report - .  (2026-06-24)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 32 nodes · 27 edges · 10 communities (4 shown, 6 thin omitted)
- Extraction: 100% EXTRACTED · 0% INFERRED · 0% AMBIGUOUS
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `ee36e6bb`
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

## God Nodes (most connected - your core abstractions)
1. `WebhookRequest` - 3 edges
2. `WebhookResponse` - 3 edges
3. `webhook()` - 3 edges
4. `test_webhook_happy_path_publishes_to_redis_stream()` - 2 edges
5. `test_webhook_happy_path_without_source()` - 2 edges
6. `test_webhook_missing_candidate_id_returns_422()` - 2 edges
7. `test_webhook_empty_signal_returns_422()` - 2 edges
8. `test_webhook_missing_signal_returns_422()` - 2 edges
9. `test_health_endpoint()` - 2 edges
10. `Service-local config surface. Thin re-export of shared settings (no extras neede` - 1 edges

## Surprising Connections (you probably didn't know these)
- `webhook()` --references--> `WebhookRequest`  [EXTRACTED]
  router.py → models.py
- `webhook()` --references--> `WebhookResponse`  [EXTRACTED]
  router.py → models.py

## Import Cycles
- None detected.

## Communities (10 total, 6 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.22
Nodes (7): TDD red-green-refactor for the ingest /webhook endpoint.  Tests mock `get_redis(, GET /health -> 200 {"status":"ok","service":"ingest"}., source is optional; omitted -> still queued with null source in the payload., Empty signal string -> pydantic 422., test_health_endpoint(), test_webhook_empty_signal_returns_422(), test_webhook_happy_path_without_source()

### Community 1 - "Community 1"
Cohesion: 0.32
Nodes (6): BaseModel, Pydantic v2 request/response models for ingest., WebhookRequest, WebhookResponse, POST /webhook — validate candidate signal and XADD to Redis stream `signals`., webhook()

## Knowledge Gaps
- **6 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `test_webhook_happy_path_publishes_to_redis_stream()` connect `Community 5` to `Community 0`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **Why does `test_webhook_missing_candidate_id_returns_422()` connect `Community 6` to `Community 0`?**
  _High betweenness centrality (0.028) - this node is a cross-community bridge._
- **What connects `Service-local config surface. Thin re-export of shared settings (no extras neede`, `FastAPI app for the ingest service (port 8002).`, `Pydantic v2 request/response models for ingest.` to the rest of the system?**
  _12 weakly-connected nodes found - possible documentation gaps or missing edges._