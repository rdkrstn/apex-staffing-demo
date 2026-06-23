"""TDD red-green-refactor for the embedding worker.

All externals are mocked: embed_one returns a fixed 1536-dim vector, redis.xreadgroup
yields one fake message, get_qdrant().upsert is a MagicMock. No live Redis/Qdrant/OpenAI.
"""
from __future__ import annotations
import json
from unittest.mock import MagicMock, patch

import pytest

from services.embedding import worker
from services.embedding.worker import _point_id, process_batch, process_message, worker_loop


FIXED_VECTOR = [0.1] * 1536


def _fake_embed(text: str) -> list[float]:
    return list(FIXED_VECTOR)


def _fake_message(candidate_id: str = "marcus-001", signal: str = "x", source: str = "seed"):
    """One XREADGROUP response entry: [(stream, [(msg_id, {field: value})])]."""
    fields = {"message": json.dumps({"candidate_id": candidate_id, "signal": signal, "source": source})}
    return [("signals", [("1-0", fields)])]


# ---------------------------------------------------------------------------
# process_message
# ---------------------------------------------------------------------------


def test_process_message_upserts_1536_dim_vector_with_payload_and_returns_stable_id():
    qdrant = MagicMock()
    log = MagicMock()
    fields = {"message": json.dumps({"candidate_id": "marcus-001", "signal": "x", "source": "seed"})}

    point_id = process_message("1-0", fields, qdrant, _fake_embed, log)

    assert point_id == _point_id("marcus-001", "x")
    qdrant.upsert.assert_called_once()
    kwargs = qdrant.upsert.call_args.kwargs
    assert kwargs["collection_name"] == "candidate_signals"
    points = kwargs["points"]
    assert len(points) == 1
    p = points[0]
    assert p["id"] == point_id
    # vector is 1536-dim
    assert len(p["vector"]) == 1536
    assert p["vector"] == FIXED_VECTOR
    # payload shape
    payload = p["payload"]
    assert payload["candidate_id"] == "marcus-001"
    assert payload["raw_text"] == "x"
    assert payload["source"] == "seed"
    assert "embedded_at" in payload
    # logging happened with candidate_id + duration_ms
    log.info.assert_called()
    extra = log.info.call_args.kwargs.get("extra", {})
    assert extra.get("candidate_id") == "marcus-001"
    assert "duration_ms" in extra


def test_process_message_idempotent_same_signal_yields_same_point_id():
    qdrant = MagicMock()
    fields = {"message": json.dumps({"candidate_id": "c-1", "signal": "same", "source": "s"})}
    id1 = process_message("1-0", fields, qdrant, _fake_embed, MagicMock())
    id2 = process_message("2-0", fields, qdrant, _fake_embed, MagicMock())
    assert id1 == id2


def test_process_message_rejects_wrong_dim_vector():
    qdrant = MagicMock()
    fields = {"message": json.dumps({"candidate_id": "c-1", "signal": "s", "source": "s"})}

    def bad_embed(_text):
        return [0.1] * 10  # wrong dim

    with pytest.raises(ValueError):
        process_message("1-0", fields, qdrant, bad_embed, MagicMock())
    qdrant.upsert.assert_not_called()


# ---------------------------------------------------------------------------
# process_batch
# ---------------------------------------------------------------------------


def test_process_batch_reads_embeds_upserts_and_acks_one_message():
    redis_client = MagicMock()
    redis_client.xreadgroup.return_value = _fake_message()
    qdrant = MagicMock()

    acked = process_batch(redis_client, qdrant, _fake_embed, MagicMock())

    assert acked == 1
    # XREADGROUP called with group + consumer + stream `>` + count/block
    args, kwargs = redis_client.xreadgroup.call_args
    # positional: groupname, consumername, streams, then kwargs count/block
    assert args[0] == "embedding-workers"
    assert args[1] == "embedding-1"
    assert args[2] == {"signals": ">"}
    assert kwargs.get("count") == 10
    assert kwargs.get("block") == 2000
    # upsert happened
    qdrant.upsert.assert_called_once()
    # XACK happened for the message id
    redis_client.xack.assert_called_once()
    ack_args, _ = redis_client.xack.call_args
    assert ack_args[0] == "signals"
    assert ack_args[1] == "embedding-workers"
    assert ack_args[2] == "1-0"


def test_process_batch_returns_zero_when_stream_empty():
    redis_client = MagicMock()
    redis_client.xreadgroup.return_value = []  # no messages
    qdrant = MagicMock()

    acked = process_batch(redis_client, qdrant, _fake_embed, MagicMock())

    assert acked == 0
    qdrant.upsert.assert_not_called()
    redis_client.xack.assert_not_called()


def test_process_batch_skips_ack_and_continues_when_embed_fails():
    """If embed raises, the message is NOT acked (so it can be redelivered) but batch continues."""
    redis_client = MagicMock()
    # redis-py returns ONE (stream, messages) tuple per stream; both messages live in it.
    redis_client.xreadgroup.return_value = [
        (
            "signals",
            [
                ("1-0", {"message": json.dumps({"candidate_id": "c-1", "signal": "s", "source": "x"})}),
                ("2-0", {"message": json.dumps({"candidate_id": "c-2", "signal": "s2", "source": "x"})}),
            ],
        ),
    ]
    qdrant = MagicMock()
    log = MagicMock()

    calls = {"n": 0}

    def flaky_embed(text: str) -> list[float]:
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("openai down")
        return FIXED_VECTOR

    acked = process_batch(redis_client, qdrant, flaky_embed, log)

    # second message succeeded -> 1 acked, first not acked
    assert acked == 1
    redis_client.xack.assert_called_once()
    ack_args, _ = redis_client.xack.call_args
    assert ack_args[2] == "2-0"
    # error was logged
    log.error.assert_called()


# ---------------------------------------------------------------------------
# ensure_group
# ---------------------------------------------------------------------------


def test_ensure_group_creates_group_and_ignores_busygroup():
    redis_client = MagicMock()
    # first call ok
    ensure_group_ok = worker.ensure_group(redis_client)
    assert ensure_group_ok is None
    redis_client.xgroup_create.assert_called_once()
    args, kwargs = redis_client.xgroup_create.call_args
    assert args[0] == "signals"
    assert args[1] == "embedding-workers"
    assert kwargs.get("mkstream") is True

    # second call raises BUSYGROUP -> swallowed
    redis_client.xgroup_create.side_effect = ResponseError("BUSYGROUP Consumer Group name already exists")
    worker.ensure_group(redis_client)  # should not raise

    # a different error should propagate
    redis_client.xgroup_create.side_effect = RuntimeError("network down")
    with pytest.raises(RuntimeError):
        worker.ensure_group(redis_client)


class ResponseError(Exception):
    pass


# ---------------------------------------------------------------------------
# worker_loop (one iteration, then stop)
# ---------------------------------------------------------------------------


def test_worker_loop_processes_one_batch_then_stops():
    """Drive worker_loop for exactly one batch: process_batch side-effect sets stop_event."""
    import asyncio

    redis_client = MagicMock()
    qdrant = MagicMock()
    log = MagicMock()
    stop_event = asyncio.Event()

    def fake_process_batch(_r, _q, _e, _l):
        # simulate one message processed, then signal stop
        stop_event.set()
        return 1

    with patch.object(worker, "process_batch", side_effect=fake_process_batch):
        asyncio.run(worker_loop(stop_event, redis_client, qdrant, _fake_embed, log))

    log.info.assert_any_call("embedding worker loop stopped")