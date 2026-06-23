"""POST /webhook — validate candidate signal and XADD to Redis stream `signals`."""
from __future__ import annotations
import json
import time

from fastapi import APIRouter

from packages.db.logging_config import setup_logging
from packages.db.redis_client import get_redis
from packages.db.settings import settings

from services.ingest.models import WebhookRequest, WebhookResponse

logger = setup_logging("ingest", settings.log_level)

router = APIRouter()


@router.post("/webhook", response_model=WebhookResponse, status_code=202)
def webhook(req: WebhookRequest) -> WebhookResponse:
    start = time.perf_counter()
    payload = {"candidate_id": req.candidate_id, "signal": req.signal, "source": req.source}
    fields = {"message": json.dumps(payload)}
    redis = get_redis()
    stream_offset = redis.xadd(settings.redis_stream, fields)
    duration_ms = int((time.perf_counter() - start) * 1000)
    logger.info(
        "ingest received",
        extra={"candidate_id": req.candidate_id, "duration_ms": duration_ms, "source": req.source},
    )
    return WebhookResponse(stream_offset=stream_offset)