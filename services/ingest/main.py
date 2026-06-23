"""FastAPI app for the ingest service (port 8002)."""
from __future__ import annotations
from fastapi import FastAPI

from services.ingest.router import router

app = FastAPI(title="apex-ingest", version="0.1.0")
app.include_router(router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "ingest"}