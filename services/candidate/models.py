"""Pydantic v2 request/response models for the candidate service."""
from __future__ import annotations
from datetime import datetime

from pydantic import BaseModel, Field


class CandidateUpsertRequest(BaseModel):
    candidate_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    role_target: str | None = None


class CandidateResponse(BaseModel):
    candidate_id: str
    name: str
    role_target: str | None = None


class SignalRequest(BaseModel):
    source: str | None = None
    raw_text: str = Field(..., min_length=1)


class SignalResponse(BaseModel):
    id: int


class SignalOut(BaseModel):
    id: int
    source: str | None = None
    raw_text: str
    created_at: datetime


class CandidateDetailResponse(BaseModel):
    candidate_id: str
    name: str
    role_target: str | None = None
    signals: list[SignalOut] = []