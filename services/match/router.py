"""POST /search — embed -> Qdrant -> Cohere rerank -> evidence-backed candidate matches."""
from __future__ import annotations
import time

import httpx
from fastapi import APIRouter

from packages.db.embeddings import embed_one
from packages.db.logging_config import setup_logging
from packages.db.qdrant_client import get_qdrant
from packages.db.rerank import rerank
from packages.db.settings import settings

from services.match.models import MatchResult, SearchRequest
from services.match.ranker import run_search

logger = setup_logging("match", settings.log_level)

router = APIRouter()


@router.post("/search", response_model=list[MatchResult])
def search(req: SearchRequest) -> list[MatchResult]:
    start = time.perf_counter()
    qdrant = get_qdrant()
    with httpx.Client(timeout=10.0) as http_client:
        raw = run_search(
            req.query,
            req.limit,
            qdrant=qdrant,
            embed_fn=embed_one,
            rerank_fn=rerank,
            http_client=http_client,
            settings_obj=settings,
            log=logger,
        )
    # router-level timing wraps the whole request (ranker logs its own inner timing too)
    duration_ms = int((time.perf_counter() - start) * 1000)
    logger.info("search_request",
                extra={"query": req.query, "hits": len(raw), "duration_ms": duration_ms})
    return [MatchResult(**r) for r in raw]