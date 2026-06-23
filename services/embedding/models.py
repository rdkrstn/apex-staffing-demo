"""Pydantic v2 model for a signal message read from the Redis `signals` stream."""
from __future__ import annotations
from pydantic import BaseModel, Field


class SignalMessage(BaseModel):
    candidate_id: str = Field(..., min_length=1)
    signal: str = Field(..., min_length=1)
    source: str | None = None