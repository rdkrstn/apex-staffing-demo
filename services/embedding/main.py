"""FastAPI app for the embedding service (port 8003).

On startup: ensure Qdrant collection exists, ensure Redis consumer group exists,
then launch the background worker task that drains the `signals` stream.
"""
from __future__ import annotations
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from packages.db.logging_config import setup_logging
from packages.db.qdrant_client import ensure_collection, get_qdrant
from packages.db.redis_client import get_redis
from packages.db.settings import settings

from services.embedding.worker import ensure_group, logger, worker_loop

stop_event = asyncio.Event()
_worker_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _worker_task
    # Qdrant collection (idempotent)
    ensure_collection(get_qdrant())
    # Redis consumer group (idempotent; BUSYGROUP is expected on restart)
    ensure_group(get_redis())

    stop_event.clear()
    _worker_task = asyncio.create_task(worker_loop(stop_event))
    logger.info("embedding service started", extra={"source": "lifespan"})
    try:
        yield
    finally:
        stop_event.set()
        if _worker_task is not None:
            _worker_task.cancel()
            try:
                await _worker_task
            except asyncio.CancelledError:
                pass
        logger.info("embedding service stopped", extra={"source": "lifespan"})


app = FastAPI(title="apex-embedding", version="0.1.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "embedding"}