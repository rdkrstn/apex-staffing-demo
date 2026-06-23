from __future__ import annotations
import httpx
from .settings import settings


class RerankError(RuntimeError):
    pass


def _cohere_rerank(query: str, documents: list[str], top_n: int | None, timeout: float = 30.0) -> list[dict]:
    body = {"model": settings.cohere_rerank_model, "query": query, "documents": documents}
    if top_n is not None:
        body["top_n"] = top_n
    resp = httpx.post(
        "https://api.cohere.com/v2/rerank",
        headers={"Authorization": f"Bearer {settings.cohere_api_key}"},
        json=body,
        timeout=timeout,
    )
    resp.raise_for_status()
    return [{"index": r["index"], "relevance_score": r["relevance_score"]} for r in resp.json()["results"]]


def _openrouter_rerank(query: str, documents: list[str], top_n: int | None, timeout: float = 30.0) -> list[dict]:
    # OpenRouter serves cohere/rerank-v3.5 at <base>/rerank with the same {index, relevance_score} shape.
    body = {"model": "cohere/rerank-v3.5", "query": query, "documents": documents}
    if top_n is not None:
        body["top_n"] = top_n
    resp = httpx.post(
        settings.openrouter_base_url.rstrip("/") + "/rerank",
        headers={"Authorization": f"Bearer {settings.openrouter_api_key}"},
        json=body,
        timeout=timeout,
    )
    resp.raise_for_status()
    return [{"index": r["index"], "relevance_score": r["relevance_score"]} for r in resp.json()["results"]]


def rerank(query: str, documents: list[str], top_n: int | None = None) -> list[dict]:
    """Rerank documents for a query. Returns list of {index, relevance_score} (score desc).
    `index` refers to position in `documents`. Tries Cohere, falls back to OpenRouter's
    cohere/rerank-v3.5 when COHERE_API_KEY is missing or the Cohere call fails."""
    if not documents:
        return []
    errors: list[str] = []
    if settings.cohere_api_key:
        try:
            return _cohere_rerank(query, documents, top_n)
        except Exception as exc:
            errors.append(f"cohere: {exc}")
    if settings.openrouter_api_key:
        try:
            return _openrouter_rerank(query, documents, top_n)
        except Exception as exc:
            errors.append(f"openrouter: {exc}")
    if errors:
        raise RerankError("rerank failed: " + "; ".join(errors))
    raise RerankError("no rerank provider configured (set COHERE_API_KEY or OPENROUTER_API_KEY)")