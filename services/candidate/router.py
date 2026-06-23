"""Candidate service HTTP endpoints (port 8001)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response

from packages.db.logging_config import setup_logging
from packages.db.settings import settings

from services.candidate import repository as repo
from services.candidate.models import (
    CandidateDetailResponse,
    CandidateResponse,
    CandidateUpsertRequest,
    SignalOut,
    SignalRequest,
    SignalResponse,
)

logger = setup_logging("candidate", settings.log_level)

router = APIRouter()


@router.post("/candidates", response_model=CandidateResponse)
def upsert_candidate(req: CandidateUpsertRequest, response: Response) -> CandidateResponse:
    """Idempotent upsert. 201 on fresh insert, 200 on update."""
    cid, name, role_target, was_inserted = repo.upsert_candidate(
        req.candidate_id, req.name, req.role_target
    )
    response.status_code = 201 if was_inserted else 200
    logger.info("candidate upserted", extra={"candidate_id": cid})
    return CandidateResponse(candidate_id=cid, name=name, role_target=role_target)


@router.get("/candidates/{candidate_id}", response_model=CandidateDetailResponse)
def get_candidate(candidate_id: str) -> CandidateDetailResponse:
    row = repo.get_candidate(candidate_id)
    if row is None:
        raise HTTPException(status_code=404, detail="candidate not found")
    signals = repo.list_signals(candidate_id)
    return CandidateDetailResponse(
        candidate_id=row[0],
        name=row[1],
        role_target=row[2],
        signals=[
            SignalOut(id=s[0], source=s[1], raw_text=s[2], created_at=s[3])
            for s in signals
        ],
    )


@router.post(
    "/candidates/{candidate_id}/signals",
    response_model=SignalResponse,
    status_code=201,
)
def add_signal(candidate_id: str, req: SignalRequest) -> SignalResponse:
    sig_id = repo.add_signal(candidate_id, req.source, req.raw_text)
    if sig_id is None:
        raise HTTPException(status_code=404, detail="candidate not found")
    logger.info("signal added", extra={"candidate_id": candidate_id})
    return SignalResponse(id=sig_id)