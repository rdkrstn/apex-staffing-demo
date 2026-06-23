"""FastAPI app for the candidate service (port 8001).

On startup the shared `init_schema()` runs `CREATE TABLE IF NOT EXISTS` for
`candidates` and `signals`, so a fresh Postgres is ready without a migration step.
"""
from __future__ import annotations
from contextlib import asynccontextmanager

from fastapi import FastAPI

from packages.db.logging_config import setup_logging
from packages.db.postgres import init_schema
from packages.db.settings import settings

from services.candidate.router import router

logger = setup_logging("candidate", settings.log_level)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_schema()
    logger.info("candidate service started", extra={"source": "lifespan"})
    try:
        yield
    finally:
        logger.info("candidate service stopped", extra={"source": "lifespan"})


app = FastAPI(title="apex-candidate", version="0.1.0", lifespan=lifespan)
app.include_router(router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "candidate"}