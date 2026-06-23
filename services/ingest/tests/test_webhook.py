"""TDD red-green-refactor for the ingest /webhook endpoint.

Tests mock `get_redis().xadd` — no live Redis required.
"""
from __future__ import annotations
import json
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    from services.ingest.main import app
    return TestClient(app)


def test_webhook_happy_path_publishes_to_redis_stream(client):
    """Valid signal -> 202 with stream_offset; xadd called with stream name + JSON containing signal."""
    payload = {"candidate_id": "c-123", "signal": "Python backend with FastAPI", "source": "resume"}
    fake_xadd_id = "1719500000000-0"

    with patch("services.ingest.router.get_redis") as mock_get_redis:
        mock_redis = MagicMock()
        mock_redis.xadd.return_value = fake_xadd_id
        mock_get_redis.return_value = mock_redis

        r = client.post("/webhook", json=payload)

    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "queued"
    assert body["stream_offset"] == fake_xadd_id

    mock_redis.xadd.assert_called_once()
    args, kwargs = mock_redis.xadd.call_args
    stream_name_arg = args[0] if args else kwargs.get("name")
    assert stream_name_arg == "signals"
    fields_arg = args[1] if len(args) > 1 else kwargs.get("fields")
    assert isinstance(fields_arg, dict)
    decoded = json.loads(fields_arg["message"]) if "message" in fields_arg else json.loads(next(iter(fields_arg.values())))
    assert decoded["candidate_id"] == "c-123"
    assert decoded["signal"] == "Python backend with FastAPI"
    assert decoded["source"] == "resume"


def test_webhook_happy_path_without_source(client):
    """source is optional; omitted -> still queued with null source in the payload."""
    payload = {"candidate_id": "c-456", "signal": "led a team of 5"}
    fake_xadd_id = "1719500000001-0"

    with patch("services.ingest.router.get_redis") as mock_get_redis:
        mock_redis = MagicMock()
        mock_redis.xadd.return_value = fake_xadd_id
        mock_get_redis.return_value = mock_redis

        r = client.post("/webhook", json=payload)

    assert r.status_code == 202
    assert r.json()["stream_offset"] == fake_xadd_id


def test_webhook_missing_candidate_id_returns_422(client):
    """Missing candidate_id -> pydantic 422."""
    with patch("services.ingest.router.get_redis") as mock_get_redis:
        mock_redis = MagicMock()
        mock_get_redis.return_value = mock_redis

        r = client.post("/webhook", json={"signal": "some signal"})

    assert r.status_code == 422
    mock_redis.xadd.assert_not_called()


def test_webhook_empty_signal_returns_422(client):
    """Empty signal string -> pydantic 422."""
    with patch("services.ingest.router.get_redis") as mock_get_redis:
        mock_redis = MagicMock()
        mock_get_redis.return_value = mock_redis

        r = client.post("/webhook", json={"candidate_id": "c-789", "signal": ""})

    assert r.status_code == 422
    mock_redis.xadd.assert_not_called()


def test_webhook_missing_signal_returns_422(client):
    """Missing signal entirely -> pydantic 422."""
    with patch("services.ingest.router.get_redis") as mock_get_redis:
        mock_redis = MagicMock()
        mock_get_redis.return_value = mock_redis

        r = client.post("/webhook", json={"candidate_id": "c-789"})

    assert r.status_code == 422


def test_health_endpoint(client):
    """GET /health -> 200 {"status":"ok","service":"ingest"}."""
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "ingest"}