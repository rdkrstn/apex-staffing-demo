"""TDD red-green-refactor for the embedding FastAPI app.

The lifespan touches real Redis/Qdrant; we mock `ensure_collection`, `ensure_group`,
and `worker_loop` so TestClient entering the lifespan stays hermetic.
"""
from __future__ import annotations
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient


def test_health_endpoint():
    """GET /health -> 200 {"status":"ok","service":"embedding"}."""
    with patch("services.embedding.main.ensure_collection") as mock_ec, patch(
        "services.embedding.main.ensure_group"
    ) as mock_eg, patch(
        "services.embedding.main.worker_loop", new=AsyncMock()
    ) as mock_loop:
        from services.embedding.main import app

        with TestClient(app) as client:
            r = client.get("/health")

    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "embedding"}
    # lifespan ran the setup steps + launched the background task
    mock_ec.assert_called_once()
    mock_eg.assert_called_once()
    mock_loop.assert_awaited_once()