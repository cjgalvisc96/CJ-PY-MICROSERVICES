"""Inbound transports: the gRPC servicer and the event handlers, called directly."""

from orders.application.commands import ConfirmOrderCommand, PlaceOrderCommand, RejectOrderCommand
from orders.application.dto import OrderLineInput, PlaceOrderInput
from orders.application.queries import GetOrderQuery
from orders.presentation.event_handlers import build_handlers
from orders.presentation.grpc_api import SERVICE_NAME, OrderServicer
from shop.orders.v1 import orders_pb2
from shopkit.messaging.in_memory import InMemoryEventPublisher

from ..support.fakes import FakeInventoryGateway, InMemoryOrderRepository

INPUT = PlaceOrderInput(
    customer_id="c-1",
    currency="USD",
    payment_token="tok_visa",
    lines=[OrderLineInput("SKU-1", 2, 1000)],
)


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


async def test_payment_events_settle_the_order_idempotently():
    repository, publisher = InMemoryOrderRepository(), InMemoryEventPublisher()
    place = PlaceOrderCommand(repository, FakeInventoryGateway(), publisher)
    confirmed = await place.execute(INPUT)
    rejected = await place.execute(INPUT)
    publisher.published.clear()
    handlers = build_handlers(
        ConfirmOrderCommand(repository, publisher), RejectOrderCommand(repository, publisher)
    )

    await handlers["PaymentAuthorized"]({"order_id": confirmed.order_id})
    await handlers["PaymentAuthorized"]({"order_id": confirmed.order_id})  # redelivery
    await handlers["PaymentDeclined"]({"order_id": rejected.order_id, "reason": "card declined"})

    query = GetOrderQuery(repository)
    assert (await query.execute(confirmed.order_id)).status == "CONFIRMED"
    declined = await query.execute(rejected.order_id)
    assert (declined.status, declined.rejection_reason) == ("REJECTED", "card declined")
    assert [e.name for e in publisher.published] == ["OrderConfirmed", "OrderRejected"]
