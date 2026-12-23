"""The inventory gateway against a fake gRPC stub: translation both ways, errors included."""

import grpc
import pytest

from orders.domain.entities import Money, OrderId, OrderLine
from orders.domain.exceptions import OutOfStockError
from orders.infrastructure.gateways import GrpcInventoryGateway
from shopkit.domain.exceptions import DependencyError, DomainValidationError

LINES = (OrderLine("SKU-1", 2, Money(1000, "USD")),)


class RpcError(grpc.aio.AioRpcError):
    def __init__(self, code: grpc.StatusCode) -> None:
        super().__init__(code, grpc.aio.Metadata(), grpc.aio.Metadata(), details="details")


class FakeStub:
    def __init__(self, error: Exception | None = None) -> None:
        self.requests: list = []
        self._error = error

    async def ReserveStock(self, request, timeout):  # noqa: N802
        self.requests.append(request)
        if self._error:
            raise self._error


def gateway(stub: FakeStub) -> GrpcInventoryGateway:
    instance = GrpcInventoryGateway(grpc.aio.insecure_channel("localhost:1"))
    instance._stub = stub  # type: ignore[assignment]
    return instance


async def test_inventory_gateway_sends_the_reservation():
    stub = FakeStub()
    order_id = OrderId.generate()

    await gateway(stub).reserve(order_id, LINES)

    (request,) = stub.requests
    assert request.order_id == str(order_id)
    assert [(line.sku, line.quantity) for line in request.lines] == [("SKU-1", 2)]


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (grpc.StatusCode.FAILED_PRECONDITION, OutOfStockError),
        (grpc.StatusCode.NOT_FOUND, DomainValidationError),
        (grpc.StatusCode.UNAVAILABLE, DependencyError),
        (grpc.StatusCode.DEADLINE_EXCEEDED, DependencyError),
    ],
)
async def test_inventory_gateway_translates_failures(code, expected):
    with pytest.raises(expected):
        await gateway(FakeStub(RpcError(code))).reserve(OrderId.generate(), LINES)
