"""The interceptors, exercised over a real in-process gRPC connection."""

import asyncio

import grpc
import pytest
from grpc_health.v1 import health_pb2, health_pb2_grpc

from shop.inventory.v1 import inventory_pb2, inventory_pb2_grpc
from shopkit.context import TRANSACTION_ID_HEADER, current_transaction_id
from shopkit.domain.exceptions import (
    ConflictError,
    DependencyError,
    DomainValidationError,
    EntityNotFoundError,
)
from shopkit.rpc.client import insecure_channel
from shopkit.rpc.server import build_server, enable_reflection, set_serving, split_method

SERVICE = "shop.inventory.v1.InventoryService"


async def finished_server_span(spans):
    """The server ends its span (and records the metric) just *after* replying, so a client that
    has its answer may be a few milliseconds ahead of the server's telemetry: wait for it."""
    for _ in range(200):
        for span in spans.get_finished_spans():
            if span.kind.name == "SERVER":
                return span
        await asyncio.sleep(0.01)
    raise AssertionError("the server span never finished")


class Servicer(inventory_pb2_grpc.InventoryServiceServicer):
    """GetStock's behavior is chosen by the requested sku."""

    def __init__(self) -> None:
        self.seen_transaction_ids: list[str | None] = []

    async def GetStock(self, request, context):  # noqa: N802
        self.seen_transaction_ids.append(current_transaction_id())
        match request.sku:
            case "missing":
                raise EntityNotFoundError("StockItem", request.sku)
            case "invalid":
                raise DomainValidationError("bad sku")
            case "conflict":
                raise ConflictError("no stock")
            case "down":
                raise DependencyError("db down")
            case "boom":
                raise RuntimeError("secret internals")
            case "abort":
                await context.abort(grpc.StatusCode.PERMISSION_DENIED, "nope")
        return inventory_pb2.GetStockResponse(sku=request.sku, available=3)


@pytest.fixture
async def rpc(signals):
    server, health_servicer = build_server(signals, port=0, max_concurrent_rpcs=8)
    port = server.add_insecure_port("127.0.0.1:0")
    servicer = Servicer()
    inventory_pb2_grpc.add_InventoryServiceServicer_to_server(servicer, server)
    enable_reflection(server, [SERVICE])
    await server.start()
    await set_serving(health_servicer, True)
    channel = insecure_channel(f"127.0.0.1:{port}", signals)
    yield inventory_pb2_grpc.InventoryServiceStub(channel), servicer, channel
    await channel.close()
    await server.stop(grace=None)


def test_split_method():
    assert split_method("/shop.orders.v1.OrderService/PlaceOrder") == (
        "shop.orders.v1.OrderService",
        "PlaceOrder",
    )


async def test_ok_call_generates_and_returns_a_transaction_id(rpc, spans, collect_metrics):
    stub, servicer, _ = rpc

    call = stub.GetStock(inventory_pb2.GetStockRequest(sku="SKU-1"))
    response = await call
    returned = dict(await call.initial_metadata())[TRANSACTION_ID_HEADER]

    assert response.available == 3
    assert servicer.seen_transaction_ids == [returned]
    server_span = await finished_server_span(spans)
    client_span = next(s for s in spans.get_finished_spans() if s.kind.name == "CLIENT")
    assert server_span.attributes["transaction.id"] == returned
    assert server_span.context.trace_id == client_span.context.trace_id  # one trace across the hop

    metrics = collect_metrics()
    (point,) = metrics["rpc.server.duration"]
    assert dict(point.attributes) == {
        "rpc.service": SERVICE,
        "rpc.method": "GetStock",
        "rpc.grpc.status_code": "OK",
    }
    assert metrics["rpc.client.duration"][0].count == 1
    assert metrics["rpc.server.active_requests"][0].value == 0
    assert metrics["rpc.server.concurrency.limit"][0].value == 8


async def test_caller_supplied_transaction_id_is_honoured(rpc):
    stub, servicer, _ = rpc

    await stub.GetStock(
        inventory_pb2.GetStockRequest(sku="SKU-1"), metadata=((TRANSACTION_ID_HEADER, "tx-123"),)
    )

    assert servicer.seen_transaction_ids == ["tx-123"]


@pytest.mark.parametrize(
    ("sku", "code", "is_fault"),
    [
        ("missing", grpc.StatusCode.NOT_FOUND, False),
        ("invalid", grpc.StatusCode.INVALID_ARGUMENT, False),
        ("conflict", grpc.StatusCode.FAILED_PRECONDITION, False),
        ("abort", grpc.StatusCode.PERMISSION_DENIED, False),
        ("down", grpc.StatusCode.UNAVAILABLE, True),
        ("boom", grpc.StatusCode.INTERNAL, True),
    ],
)
async def test_errors_map_to_status_codes(rpc, spans, collect_metrics, sku, code, is_fault):
    stub, _, _ = rpc

    with pytest.raises(grpc.aio.AioRpcError) as raised:
        await stub.GetStock(inventory_pb2.GetStockRequest(sku=sku))

    assert raised.value.code() is code
    assert "secret" not in (raised.value.details() or "")  # internals never leak
    server_span = await finished_server_span(spans)
    (point,) = collect_metrics()["rpc.server.duration"]
    assert point.attributes["rpc.grpc.status_code"] == code.name
    assert server_span.status.status_code.name == ("ERROR" if is_fault else "UNSET")


async def test_health_checks_are_served_but_not_measured(rpc, collect_metrics):
    _, _, channel = rpc

    response = await health_pb2_grpc.HealthStub(channel).Check(health_pb2.HealthCheckRequest())

    assert response.status == health_pb2.HealthCheckResponse.SERVING
    assert "rpc.server.duration" not in collect_metrics()
