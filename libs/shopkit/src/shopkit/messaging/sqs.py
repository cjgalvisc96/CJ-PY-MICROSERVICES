"""SQS consumer for events routed by EventBridge rules (bus -> rule -> queue -> this).

Delivery is at-least-once: handlers must be idempotent. A failed message is not deleted; SQS
redelivers it after the visibility timeout and moves it to the DLQ after `maxReceiveCount`.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

from opentelemetry import context as otel_context
from opentelemetry import trace
from opentelemetry.trace import SpanKind

from shopkit.messaging.envelope import ReceivedEvent, from_eventbridge
from shopkit.observability.metrics import GoldenSignals

logger = logging.getLogger("shopkit.messaging.sqs")
tracer = trace.get_tracer("shopkit.messaging")

EventHandler = Callable[[dict[str, Any]], Awaitable[None]]


class SqsConsumer:
    def __init__(
        self,
        client: Any,
        *,
        queue_name: str,
        handlers: dict[str, EventHandler],
        signals: GoldenSignals,
        concurrency: int = 4,
        wait_seconds: int = 10,
        retry_delay_seconds: float = 2.0,
    ) -> None:
        self._client = client
        self._queue_name = queue_name
        self._handlers = handlers
        self._signals = signals
        self._concurrency = concurrency
        self._wait_seconds = wait_seconds
        self._retry_delay_seconds = retry_delay_seconds
        self._queue_url: str | None = None
        self._stopping = asyncio.Event()

    @property
    def queue_name(self) -> str:
        return self._queue_name

    def stop(self) -> None:
        self._stopping.set()

    def depth(self) -> int:
        """Visible backlog; sync on purpose (called from the metrics export thread)."""
        attributes = self._client.get_queue_attributes(
            QueueUrl=self._resolve_url(), AttributeNames=["ApproximateNumberOfMessages"]
        )
        return int(attributes["Attributes"]["ApproximateNumberOfMessages"])

    def _resolve_url(self) -> str:
        if self._queue_url is None:
            url: str = self._client.get_queue_url(QueueName=self._queue_name)["QueueUrl"]
            self._queue_url = url
        return self._queue_url

    async def run(self) -> None:
        logger.info("consumer.started", extra={"queue": self._queue_name})
        while not self._stopping.is_set():
            try:
                messages = await asyncio.to_thread(self._receive)
            except Exception:
                logger.exception("consumer.receive_failed", extra={"queue": self._queue_name})
                await asyncio.sleep(self._retry_delay_seconds)
                continue
            await asyncio.gather(*(self.process(message) for message in messages))
        logger.info("consumer.stopped", extra={"queue": self._queue_name})

    def _receive(self) -> list[dict[str, Any]]:
        response = self._client.receive_message(
            QueueUrl=self._resolve_url(),
            MaxNumberOfMessages=min(self._concurrency, 10),
            WaitTimeSeconds=self._wait_seconds,
        )
        return response.get("Messages", [])

    async def process(self, message: dict[str, Any]) -> None:
        try:
            event = from_eventbridge(message["Body"])
        except ValueError, KeyError:
            logger.exception("consumer.malformed_message", extra={"queue": self._queue_name})
            return  # left on the queue -> DLQ after maxReceiveCount
        token = otel_context.attach(event.context)
        try:
            await self._handle(event, message["ReceiptHandle"])
        finally:
            otel_context.detach(token)

    async def _handle(self, event: ReceivedEvent, receipt_handle: str) -> None:
        handler = self._handlers.get(event.event_type)
        outcome = "ok"
        started = time.perf_counter()
        with tracer.start_as_current_span(
            f"process {event.event_type}",
            kind=SpanKind.CONSUMER,
            attributes={
                "messaging.system": "aws_sqs",
                "messaging.destination.name": self._queue_name,
                "messaging.operation.type": "process",
                "messaging.message.id": event.event_id,
            },
        ) as span:
            try:
                if handler is None:
                    outcome = "ignored"  # a rule routed something we do not handle: ack it
                else:
                    await handler(event.data)
                await asyncio.to_thread(
                    self._client.delete_message,
                    QueueUrl=self._resolve_url(),
                    ReceiptHandle=receipt_handle,
                )
            except Exception as exc:
                outcome = "error"
                span.record_exception(exc)
                span.set_status(trace.StatusCode.ERROR, type(exc).__name__)
                logger.exception("event.failed", extra={"event_type": event.event_type})
            finally:
                elapsed = time.perf_counter() - started
                self._signals.messaging_process_duration.record(
                    elapsed,
                    {
                        "messaging.destination.name": self._queue_name,
                        "event_type": event.event_type if handler else "unhandled",
                        "outcome": outcome,
                    },
                )
                logger.info(
                    "event.processed",
                    extra={
                        "event_type": event.event_type,
                        "queue": self._queue_name,
                        "outcome": outcome,
                        "duration_ms": round(elapsed * 1000, 2),
                    },
                )
