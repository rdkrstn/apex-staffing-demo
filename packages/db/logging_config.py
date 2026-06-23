from __future__ import annotations
import json, logging, sys
from datetime import datetime, timezone

_EXTRA_KEYS = ("candidate_id", "query", "duration_ms", "error", "stream_offset", "hits", "source")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": record.name,
            "msg": record.getMessage(),
        }
        for k in _EXTRA_KEYS:
            if k in record.__dict__:
                payload[k] = record.__dict__[k]
        return json.dumps(payload)


def setup_logging(service_name: str, level: str = "INFO") -> logging.Logger:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger(service_name)
    logger.handlers.clear()
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger