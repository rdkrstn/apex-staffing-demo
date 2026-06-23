"""Pydantic v2 request/response models for ingest."""
from __future__ import annotations
from pydantic import BaseModel, Field


class WebhookRequest(BaseModel):
    candidate_id: str = Field(..., min_length=1)
    signal: str = Field(..., min_length=1)
    source: str | None = None


class WebhookResponse(BaseModel):
    status: str = "queued"
    stream_offset: str