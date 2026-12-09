"""Structured JSON logs on stdout, correlated with traces.

Every line carries `trace_id`, `span_id` and `transaction_id`, so Loki can jump to the Tempo trace
and a single transaction id finds the whole journey across services.
"""

import json
import logging
from typing import Any

from opentelemetry import trace

from shopkit.context import current_transaction_id

_RESERVED = frozenset(logging.LogRecord("", 0, "", 0, "", None, None).__dict__) | {
    "message",
    "asctime",
    "taskName",
}


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str = "", environment: str = "") -> None:
        super().__init__()
        self._static = {"service": service, "env": environment}

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            **self._static,
        }
        span_context = trace.get_current_span().get_span_context()
        if span_context.is_valid:
            payload["trace_id"] = format(span_context.trace_id, "032x")
            payload["span_id"] = format(span_context.span_id, "016x")
        if transaction_id := current_transaction_id():
            payload["transaction_id"] = transaction_id
        for key, value in record.__dict__.items():
            if key not in _RESERVED and not key.startswith("_"):
                payload[key] = value
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO", *, service: str = "", environment: str = "") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter(service, environment))
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO), handlers=[handler], force=True
    )
    for noisy in ("botocore", "boto3", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
