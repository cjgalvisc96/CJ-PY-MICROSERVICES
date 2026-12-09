"""Adapters against fakes of their SDKs: DynamoDB table, gRPC stub."""

import grpc
import pytest

from orders.application.get_order import GetOrderQuery
from orders.application.place_order import PlaceOrderCommand
from orders.domain.exceptions import OutOfStockError
from orders.domain.order import Order
from orders.domain.value_objects import Money, OrderId, OrderLine
from orders.infrastructure.dynamo import DynamoOrderRepository
from orders.infrastructure.inventory_grpc import GrpcInventoryGateway
from orders.presentation.grpc_api import SERVICE_NAME, OrderServicer
from shop.orders.v1 import orders_pb2
from shopkit.domain import DependencyError, DomainValidationError
from shopkit.messaging.in_memory import InMemoryEventPublisher

from .fakes import FakeInventoryGateway, InMemoryOrderRepository

LINES = (OrderLine("SKU-1", 2, Money(1000, "USD")),)


class FakeTable:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}

    def get_item(self, Key, **_):  # noqa: N803
        item = self.items.get(Key["order_id"])
        return {"Item": dict(item)} if item else {}

    def put_item(self, Item):  # noqa: N803
        self.items[Item["order_id"]] = dict(Item)


async def test_order_repository_round_trip():
    repository = DynamoOrderRepository(FakeTable())
    order = Order.place(customer_id="c-1", lines=LINES, payment_token="t")
    order.reject("card declined")
    assert await repository.get(order.id) is None

    await repository.save(order)
    loaded = await repository.get(order.id)

    assert loaded is not None
    assert (loaded.id, loaded.lines, loaded.total) == (order.id, LINES, Money(2000, "USD"))
    assert (loaded.status, loaded.rejection_reason) == (order.status, "card declined")
    assert loaded.pull_events() == []  # rehydration records nothing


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


async def test_grpc_servicer_translates_to_use_cases():
    repository = InMemoryOrderRepository()
    servicer = OrderServicer(
        PlaceOrderCommand(repository, FakeInventoryGateway(), InMemoryEventPublisher()),
        GetOrderQuery(repository),
    )

    placed = await servicer.PlaceOrder(
        orders_pb2.PlaceOrderRequest(
            customer_id="c-1",
            payment_token="tok_visa",
            lines=[orders_pb2.OrderLine(sku="SKU-1", quantity=2, unit_price_cents=1000)],
        ),
        None,
    )
    fetched = await servicer.GetOrder(
        orders_pb2.GetOrderRequest(order_id=placed.order.order_id), None
    )

    assert placed.order.status == orders_pb2.ORDER_STATUS_PENDING
    assert (placed.order.total_cents, placed.order.currency) == (2000, "USD")
    assert fetched.order == placed.order
    assert SERVICE_NAME == "shop.orders.v1.OrderService"
