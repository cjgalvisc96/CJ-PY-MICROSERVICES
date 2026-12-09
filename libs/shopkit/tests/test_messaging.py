import json
from dataclasses import dataclass
from typing import Any

import pytest
from opentelemetry import context as otel_context
from opentelemetry import trace

from shopkit.context import current_transaction_id, with_transaction_id
from shopkit.domain import DomainEvent
from shopkit.messaging.envelope import from_eventbridge, to_detail
from shopkit.messaging.eventbridge import EventBridgePublisher, EventPublishError
from shopkit.messaging.in_memory import InMemoryEventPublisher
from shopkit.messaging.sqs import SqsConsumer


@dataclass(frozen=True, kw_only=True)
class OrderPlaced(DomainEvent):
    order_id: str


class FakeEvents:
    def __init__(self, fail: bool = False) -> None:
        self.entries: list[dict[str, Any]] = []
        self._fail = fail

    def put_events(self, Entries):  # noqa: N803 (boto3 keyword)
        self.entries.extend(Entries)
        if self._fail:
            return {"FailedEntryCount": 1, "Entries": [{"ErrorCode": "InternalFailure"}]}
        return {"FailedEntryCount": 0, "Entries": [{"EventId": "1"} for _ in Entries]}


class FakeSqs:
    def __init__(self, messages: list[dict[str, Any]] | None = None) -> None:
        self.messages = messages or []
        self.deleted: list[str] = []

    def get_queue_url(self, QueueName):  # noqa: N803
        return {"QueueUrl": f"http://sqs/{QueueName}"}

    def get_queue_attributes(self, QueueUrl, AttributeNames):  # noqa: N803
        return {"Attributes": {"ApproximateNumberOfMessages": str(len(self.messages))}}

    def receive_message(self, **_):
        batch, self.messages = self.messages, []
        return {"Messages": batch}

    def delete_message(self, QueueUrl, ReceiptHandle):  # noqa: N803
        self.deleted.append(ReceiptHandle)


def sqs_message(detail_type: str, detail: str, handle: str = "rh-1") -> dict[str, Any]:
    body = {"detail-type": detail_type, "source": "shop.orders", "detail": json.loads(detail)}
    return {"Body": json.dumps(body), "ReceiptHandle": handle}


async def test_publish_then_consume_keeps_trace_and_transaction_id(signals, spans, collect_metrics):
    events_client = FakeEvents()
    publisher = EventBridgePublisher(events_client, bus_name="shop-test", source="shop.orders")
    token = otel_context.attach(with_transaction_id("tx-42"))
    try:
        with trace.get_tracer("test").start_as_current_span("place order") as root:
            await publisher.publish_all([OrderPlaced(order_id="o-1")])
    finally:
        otel_context.detach(token)

    (entry,) = events_client.entries
    assert (entry["EventBusName"], entry["Source"], entry["DetailType"]) == (
        "shop-test",
        "shop.orders",
        "OrderPlaced",
    )

    seen: dict[str, Any] = {}

    async def handler(data: dict[str, Any]) -> None:
        seen["data"] = data
        seen["transaction_id"] = current_transaction_id()

    sqs = FakeSqs()
    consumer = SqsConsumer(sqs, queue_name="q", handlers={"OrderPlaced": handler}, signals=signals)
    await consumer.process(sqs_message("OrderPlaced", entry["Detail"]))

    assert seen == {"data": {"order_id": "o-1"}, "transaction_id": "tx-42"}
    assert sqs.deleted == ["rh-1"]
    consumer_span = next(s for s in spans.get_finished_spans() if s.kind.name == "CONSUMER")
    assert consumer_span.context.trace_id == root.get_span_context().trace_id
    assert consumer_span.attributes["transaction.id"] == "tx-42"
    (point,) = collect_metrics()["messaging.process.duration"]
    assert dict(point.attributes) == {
        "messaging.destination.name": "q",
        "event_type": "OrderPlaced",
        "outcome": "ok",
    }


async def test_failed_handler_leaves_the_message_for_redelivery(signals, collect_metrics):
    async def handler(_: dict[str, Any]) -> None:
        raise RuntimeError("downstream broke")

    sqs = FakeSqs()
    consumer = SqsConsumer(sqs, queue_name="q", handlers={"OrderPlaced": handler}, signals=signals)

    await consumer.process(sqs_message("OrderPlaced", to_detail(OrderPlaced(order_id="o-1"))))

    assert sqs.deleted == []
    assert collect_metrics()["messaging.process.duration"][0].attributes["outcome"] == "error"


async def test_unhandled_event_type_is_acknowledged_with_bounded_label(signals, collect_metrics):
    sqs = FakeSqs()
    consumer = SqsConsumer(sqs, queue_name="q", handlers={}, signals=signals)

    await consumer.process(sqs_message("SomethingElse", to_detail(OrderPlaced(order_id="o-1"))))

    assert sqs.deleted == ["rh-1"]
    attributes = collect_metrics()["messaging.process.duration"][0].attributes
    assert (attributes["event_type"], attributes["outcome"]) == ("unhandled", "ignored")


async def test_malformed_message_is_not_acknowledged(signals):
    sqs = FakeSqs()
    consumer = SqsConsumer(sqs, queue_name="q", handlers={}, signals=signals)

    await consumer.process({"Body": "not json", "ReceiptHandle": "rh-1"})

    assert sqs.deleted == []


async def test_run_drains_the_queue_until_stopped(signals):
    handled: list[str] = []

    async def handler(data: dict[str, Any]) -> None:
        handled.append(data["order_id"])
        consumer.stop()

    sqs = FakeSqs([sqs_message("OrderPlaced", to_detail(OrderPlaced(order_id="o-1")))])
    consumer = SqsConsumer(
        sqs, queue_name="q", handlers={"OrderPlaced": handler}, signals=signals, wait_seconds=0
    )
    assert consumer.depth() == 1

    await consumer.run()

    assert handled == ["o-1"]
    assert consumer.depth() == 0


async def test_rejected_entries_raise():
    publisher = EventBridgePublisher(FakeEvents(fail=True), bus_name="b", source="s")
    with pytest.raises(EventPublishError):
        await publisher.publish_all([OrderPlaced(order_id="o-1")])


async def test_envelope_without_metadata_gets_a_fresh_transaction_id():
    event = from_eventbridge(json.dumps({"detail-type": "X", "detail": {"data": {"a": 1}}}))
    assert event.data == {"a": 1}
    assert event.transaction_id


async def test_in_memory_publisher_collects_events():
    publisher = InMemoryEventPublisher()
    await publisher.publish_all([OrderPlaced(order_id="o-1")])
    assert [e.name for e in publisher.published] == ["OrderPlaced"]
