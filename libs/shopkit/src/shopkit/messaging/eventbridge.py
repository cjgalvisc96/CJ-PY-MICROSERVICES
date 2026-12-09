"""EventBridge adapter for the `EventPublisher` port."""

import asyncio
import logging
from typing import Any

from opentelemetry import trace
from opentelemetry.trace import SpanKind

from shopkit.domain.events import DomainEvent
from shopkit.messaging.envelope import to_detail

logger = logging.getLogger("shopkit.messaging.eventbridge")
tracer = trace.get_tracer("shopkit.messaging")

_MAX_BATCH = 10  # PutEvents hard limit


class EventPublishError(RuntimeError):
    pass


class EventBridgePublisher:
    def __init__(self, client: Any, *, bus_name: str, source: str) -> None:
        self._client = client
        self._bus_name = bus_name
        self._source = source

    async def publish_all(self, events: list[DomainEvent]) -> None:
        for start in range(0, len(events), _MAX_BATCH):
            await self._publish_batch(events[start : start + _MAX_BATCH])

    async def _publish_batch(self, events: list[DomainEvent]) -> None:
        names = ",".join(event.name for event in events)
        with tracer.start_as_current_span(
            f"publish {names}",
            kind=SpanKind.PRODUCER,
            attributes={
                "messaging.system": "aws_eventbridge",
                "messaging.destination.name": self._bus_name,
                "messaging.operation.type": "publish",
            },
        ):
            # Built inside the span so each event's traceparent points at this publish span.
            entries = [
                {
                    "EventBusName": self._bus_name,
                    "Source": self._source,
                    "DetailType": event.name,
                    "Detail": to_detail(event),
                }
                for event in events
            ]
            response = await asyncio.to_thread(self._client.put_events, Entries=entries)
            if response.get("FailedEntryCount", 0):
                failed = [e for e in response.get("Entries", []) if "ErrorCode" in e]
                raise EventPublishError(f"EventBridge rejected {len(failed)} event(s): {failed}")
        for event in events:
            logger.info("event.published", extra={"event_type": event.name, "bus": self._bus_name})
