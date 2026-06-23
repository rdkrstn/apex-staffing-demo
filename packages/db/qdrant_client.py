from __future__ import annotations
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams
from .settings import settings


def get_qdrant() -> QdrantClient:
    return QdrantClient(url=settings.qdrant_url)


def ensure_collection(client: QdrantClient | None = None) -> None:
    """Create the candidate_signals collection if it doesn't exist (idempotent)."""
    client = client or get_qdrant()
    if not client.collection_exists(settings.qdrant_collection):
        client.create_collection(
            settings.qdrant_collection,
            vectors_config=VectorParams(size=settings.embedding_dim, distance=Distance.COSINE),
        )