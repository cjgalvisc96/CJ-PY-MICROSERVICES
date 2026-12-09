"""The integration-event envelope carried in the EventBridge `detail` field.

    {"metadata": {"event_id", "occurred_at", "transaction_id", "trace": {"traceparent", ...}},
     "data": {...event payload...}}

`metadata.trace` is a W3C propagation carrier, so a consumer continues the producer's trace
across the asynchronous hop; `transaction_id` is duplicated for humans and non-OTel consumers.
"""

import json
from dataclasses import dataclass
from typing import Any

from opentelemetry import propagate
from opentelemetry.context import Context

from shopkit.context import current_transaction_id, new_transaction_id, with_transaction_id
from shopkit.domain.events import DomainEvent


def to_detail(event: DomainEvent) -> str:
    trace_carrier: dict[str, str] = {}
    propagate.inject(trace_carrier)
    return json.dumps(
        {
            "metadata": {
                "event_id": str(event.event_id),
                "occurred_at": event.occurred_at.isoformat(),
                "transaction_id": current_transaction_id(),
                "trace": trace_carrier,
            },
            "data": event.payload(),
        },
        default=str,
    )


@dataclass(frozen=True)
class ReceivedEvent:
    event_type: str
    source: str
    event_id: str
    transaction_id: str
    data: dict[str, Any]
    context: Context  # trace context + transaction-id baggage, ready to attach


def from_eventbridge(body: str) -> ReceivedEvent:
    """Parse an SQS message body written by an EventBridge rule target."""
    event = json.loads(body)
    detail = event.get("detail") or {}
    metadata = detail.get("metadata") or {}
    transaction_id = metadata.get("transaction_id") or new_transaction_id()
    ctx = with_transaction_id(transaction_id, propagate.extract(metadata.get("trace") or {}))
    return ReceivedEvent(
        event_type=event.get("detail-type", ""),
        source=event.get("source", ""),
        event_id=metadata.get("event_id") or event.get("id", ""),
        transaction_id=transaction_id,
        data=detail.get("data") or {},
        context=ctx,
    )
