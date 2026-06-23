"""Pydantic v2 request/response models for the match service."""
from __future__ import annotations
from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(..., description="Natural-language query describing the role.")
    limit: int = Field(3, ge=1, le=20, description="Max number of matches to return.")


class MatchResult(BaseModel):
    candidate_id: str
    name: str
    score: float
    evidence_quote: str