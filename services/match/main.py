"""FastAPI app for the match service (port 8000)."""
from __future__ import annotations
from fastapi import FastAPI

from services.match.router import router

app = FastAPI(title="apex-match", version="0.1.0")
app.include_router(router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "match"}