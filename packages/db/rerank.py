from __future__ import annotations
import httpx
from .settings import settings


class RerankError(RuntimeError):
    pass


def rerank(query: str, documents: list[str], top_n: int | None = None) -> list[dict]:
    """Cohere Rerank. Returns list of {index, relevance_score} sorted by score desc.
    `index` refers to position in `documents`."""
    if not documents:
        return []
    body = {"model": settings.cohere_rerank_model, "query": query, "documents": documents}
    if top_n is not None:
        body["top_n"] = top_n
    resp = httpx.post(
        "https://api.cohere.com/v2/rerank",
        headers={"Authorization": f"Bearer {settings.cohere_api_key}"},
        json=body,
        timeout=30.0,
    )
    resp.raise_for_status()
    return [{"index": r["index"], "relevance_score": r["relevance_score"]} for r in resp.json()["results"]]