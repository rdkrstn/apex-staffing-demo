"""Pure search-rank pipeline: embed -> Qdrant search -> group -> Cohere rerank -> name join.

Exposed as a single callable ``run_search`` with fully injectable clients so tests can
substitute fakes for every external dependency (Qdrant, embeddings, rerank, candidate HTTP).
No I/O happens at import time.
"""
from __future__ import annotations
import logging
import time
from typing import Any, Callable, Protocol

import httpx

from packages.db.embeddings import embed_one
from packages.db.rerank import rerank
from packages.db.settings import Settings, settings

# Module-level fallback logger; the router passes its own structured logger into run_search.
logger = logging.getLogger("match")


class _QdrantLike(Protocol):
    def search(self, *, collection_name: str, query_vector: list[float],
                limit: int, with_payload: bool = True, with_vectors: bool = False) -> list[Any]: ...


def _fetch_name(http_client: httpx.Client, candidate_url: str, candidate_id: str,
                log: Any) -> str:
    """GET {candidate_url}/candidates/{id} -> name. On any error, return '' and log."""
    try:
        resp = http_client.get(f"{candidate_url.rstrip('/')}/candidates/{candidate_id}")
        resp.raise_for_status()
        return resp.json().get("name", "")
    except Exception as exc:  # network, status, decode — never fatal to the search
        log.warning("candidate_name_fetch_failed",
                    extra={"candidate_id": candidate_id, "error": str(exc)})
        return ""


def run_search(
    query: str,
    limit: int,
    *,
    qdrant: Any,
    embed_fn: Callable[[str], list[float]] = embed_one,
    rerank_fn: Callable[..., list[dict]] = rerank,
    http_client: httpx.Client | None = None,
    settings_obj: Settings = settings,
    log: Any = logger,
) -> list[dict]:
    """Run the frozen match pipeline and return a list of result dicts.

    Each result: ``{"candidate_id","name","score","evidence_quote"}``.
    All externals are injectable; the router wires real clients, tests wire fakes.
    """
    if not query:
        return []

    owns_http = http_client is None
    http_client = http_client or httpx.Client(timeout=10.0)
    try:
        start = time.perf_counter()

        # 1. Embed the query.
        vec = embed_fn(query)

        # 2. Vector search Qdrant.
        points = qdrant.search(
            collection_name=settings_obj.qdrant_collection,
            query_vector=vec,
            limit=settings_obj.search_top_k,
            with_payload=True,
            with_vectors=False,
        )

        # 3. Group points by candidate_id; track max Qdrant score + its raw_text.
        groups: dict[str, dict[str, Any]] = {}
        order: list[str] = []  # stable candidate insertion order
        for p in points:
            payload = getattr(p, "payload", None) or {}
            cid = payload.get("candidate_id")
            if not cid:
                continue
            raw_text = payload.get("raw_text", "")
            if cid not in groups:
                groups[cid] = {"max_score": -1.0, "evidence": "", "texts": []}
                order.append(cid)
            g = groups[cid]
            g["texts"].append(raw_text)
            if p.score > g["max_score"]:
                g["max_score"] = float(p.score)
                g["evidence"] = raw_text

        if not groups:
            return []

        # 4. Build rerank documents (first ~3 signals joined by " | ").
        candidate_ids = order
        docs = [" | ".join(groups[cid]["texts"][:3]) for cid in candidate_ids]

        # 5. Cohere rerank (sorted desc by relevance_score), top `limit`.
        rerank_results = rerank_fn(query, docs, top_n=limit)

        # 6. Join names + assemble output (top `limit`).
        results: list[dict] = []
        for r in rerank_results[:limit]:
            idx = r["index"]
            if idx < 0 or idx >= len(candidate_ids):
                continue
            cid = candidate_ids[idx]
            g = groups[cid]
            name = _fetch_name(http_client, settings_obj.candidate_url, cid, log)
            results.append({
                "candidate_id": cid,
                "name": name,
                "score": float(r["relevance_score"]),
                "evidence_quote": g["evidence"],
            })

        duration_ms = int((time.perf_counter() - start) * 1000)
        log.info("search_complete",
                 extra={"query": query, "hits": len(results), "duration_ms": duration_ms})
        return results
    finally:
        if owns_http:
            http_client.close()