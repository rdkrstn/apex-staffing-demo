"""Stream consumer: Redis XREADGROUP -> embed_one -> Qdrant upsert -> XACK.

The worker is a sync `process_batch` callable (one XREADGROUP cycle) wrapped by an
async `worker_loop` that drives it in a background task via `asyncio.to_thread`.
All externals (redis, qdrant, embed_one) are injectable so tests mock everything.
"""
from __future__ import annotations
import asyncio
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

from packages.db.embeddings import embed_one
from packages.db.logging_config import setup_logging
from packages.db.qdrant_client import get_qdrant
from packages.db.redis_client import get_redis
from packages.db.settings import settings

from services.embedding.models import SignalMessage

logger = setup_logging("embedding", settings.log_level)

CONSUMER_NAME = "embedding-1"
BLOCK_MS = 2000
COUNT = 10


def _point_id(candidate_id: str, raw_text: str) -> str:
    """Stable uuid5 so re-embedding the same signal is idempotent."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{candidate_id}|{raw_text}"))


def _decode_field(fields: dict, key: str) -> str:
    """Read a field from an XREADGROUP message dict (decode_responses=True -> str keys)."""
    if key in fields:
        return fields[key]
    # bytes fallback: match by decoded key
    kb = key.encode()
    for k, v in fields.items():
        if k == kb:
            return v
    raise KeyError(key)


def ensure_group(redis_client: Any) -> None:
    """Create the Redis consumer group on the `signals` stream if missing (idempotent)."""
    try:
        redis_client.xgroup_create(settings.redis_stream, settings.redis_group, id="0", mkstream=True)
    except Exception as exc:
        # BUSYGROUP -> group already exists; anything else is a real error.
        if "BUSYGROUP" not in str(exc):
            raise


def process_message(
    msg_id: str,
    fields: dict,
    qdrant_client: Any,
    embed_fn: Callable[[str], list[float]],
    log: Any = logger,
) -> str:
    """Embed one signal and upsert it into Qdrant. Returns the Qdrant point id."""
    start = time.perf_counter()
    raw = _decode_field(fields, "message")
    data = json.loads(raw)
    msg = SignalMessage(**data)
    vector = embed_fn(msg.signal)
    if len(vector) != settings.embedding_dim:
        raise ValueError(f"embedding dim {len(vector)} != expected {settings.embedding_dim}")

    point_id = _point_id(msg.candidate_id, msg.signal)
    qdrant_client.upsert(
        collection_name=settings.qdrant_collection,
        points=[
            {
                "id": point_id,
                "vector": vector,
                "payload": {
                    "candidate_id": msg.candidate_id,
                    "source": msg.source,
                    "raw_text": msg.signal,
                    "embedded_at": datetime.now(timezone.utc).isoformat(),
                },
            }
        ],
    )
    duration_ms = int((time.perf_counter() - start) * 1000)
    log.info(
        "embedded signal",
        extra={"candidate_id": msg.candidate_id, "duration_ms": duration_ms, "source": msg.source},
    )
    return point_id


def process_batch(
    redis_client: Any,
    qdrant_client: Any,
    embed_fn: Callable[[str], list[float]],
    log: Any = logger,
) -> int:
    """One XREADGROUP cycle: read up to COUNT messages, embed+upsert+ack each. Returns count acked."""
    response = redis_client.xreadgroup(
        settings.redis_group,
        CONSUMER_NAME,
        {settings.redis_stream: ">"},
        count=COUNT,
        block=BLOCK_MS,
    )
    if not response:
        return 0
    _stream, messages = response[0]
    acked = 0
    for msg_id, fields in messages:
        try:
            process_message(msg_id, fields, qdrant_client, embed_fn, log)
            redis_client.xack(settings.redis_stream, settings.redis_group, msg_id)
            acked += 1
        except Exception as exc:
            log.error(
                "process message failed",
                extra={"error": str(exc), "stream_offset": msg_id},
            )
    return acked


async def worker_loop(
    stop_event: asyncio.Event,
    redis_client: Any | None = None,
    qdrant_client: Any | None = None,
    embed_fn: Callable[[str], list[float]] | None = None,
    log: Any = None,
) -> None:
    """Long-running consumer loop. Exits cleanly when stop_event is set or task is cancelled."""
    redis_client = redis_client or get_redis()
    qdrant_client = qdrant_client or get_qdrant()
    embed_fn = embed_fn or embed_one
    log = log or logger
    ensure_group(redis_client)
    log.info("embedding worker loop started")
    while not stop_event.is_set():
        try:
            await asyncio.to_thread(process_batch, redis_client, qdrant_client, embed_fn, log)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.error("worker iteration failed", extra={"error": str(exc)})
    log.info("embedding worker loop stopped")