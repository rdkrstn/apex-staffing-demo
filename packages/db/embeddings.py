from __future__ import annotations
import httpx
from .settings import settings

# Thin OpenAI-compatible embeddings client. Primary: OpenAI. Fallback: AIML API (same model name).
# Uses raw httpx to avoid pulling the full openai SDK into every service's hot path; the SDK is
# available as a fallback dependency if streaming/advanced features are needed later.


class EmbeddingsError(RuntimeError):
    pass


def _embed_batch(texts: list[str], base_url: str, api_key: str, model: str, timeout: float = 30.0) -> list[list[float]]:
    resp = httpx.post(
        f"{base_url.rstrip('/')}/embeddings",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "input": texts},
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    # OpenAI orders embeddings by input index
    return [d["embedding"] for d in sorted(data["data"], key=lambda x: x["index"])]


def embed(texts: list[str]) -> list[list[float]]:
    """Embed a batch of texts with text-embedding-3-small. Tries OpenAI, falls back to AIML."""
    if not texts:
        return []
    try:
        return _embed_batch(texts, settings.openai_embedding_base_url, settings.openai_api_key, settings.embedding_model)
    except Exception as exc:
        if not settings.aiml_api_key:
            raise EmbeddingsError(f"openai embed failed and no aiml fallback key set: {exc}") from exc
        return _embed_batch(texts, settings.aiml_base_url, settings.aiml_api_key, settings.embedding_model)


def embed_one(text: str) -> list[float]:
    return embed([text])[0]