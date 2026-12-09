import pytest

from orders.application.dto import OrderLineInput, PlaceOrderInput
from orders.application.get_order import GetOrderQuery
from orders.application.place_order import PlaceOrderCommand
from orders.application.settle_order import ConfirmOrderCommand, RejectOrderCommand
from orders.domain.exceptions import OrderNotFoundError, OutOfStockError
from orders.domain.order import Order
from orders.domain.value_objects import Money, OrderId, OrderLine, OrderStatus
from orders.presentation.event_handlers import build_handlers
from shopkit.domain import ConflictError, DomainValidationError
from shopkit.messaging.in_memory import InMemoryEventPublisher

from .fakes import FakeInventoryGateway, InMemoryOrderRepository

LINES = (OrderLine("SKU-1", 2, Money(1000, "USD")), OrderLine("SKU-2", 1, Money(550, "USD")))
INPUT = PlaceOrderInput(
    customer_id="c-1",
    currency="USD",
    payment_token="tok_visa",
    lines=[OrderLineInput("SKU-1", 2, 1000), OrderLineInput("SKU-2", 1, 550)],
)


class TestOrder:
    def test_place_computes_total_and_records_order_placed(self):
        order = Order.place(customer_id="c-1", lines=LINES, payment_token="tok_visa")

        assert order.status is OrderStatus.PENDING
        assert order.total == Money(2550, "USD")
        (event,) = order.pull_events()
        assert event.payload() == {
            "order_id": str(order.id),
            "customer_id": "c-1",
            "total_cents": 2550,
            "currency": "USD",
            "payment_token": "tok_visa",
        }

    def test_confirm_and_reject_are_idempotent_but_exclusive(self):
        order = Order.place(customer_id="c-1", lines=LINES, payment_token="t")
        order.pull_events()
        order.confirm()
        order.confirm()
        assert [e.name for e in order.pull_events()] == ["OrderConfirmed"]
        with pytest.raises(ConflictError):
            order.reject("late decline")

        other = Order.place(customer_id="c-1", lines=LINES, payment_token="t")
        other.pull_events()
        other.reject("card declined")
        other.reject("card declined")
        assert [e.name for e in other.pull_events()] == ["OrderRejected"]
        assert other.rejection_reason == "card declined"
        with pytest.raises(ConflictError):
            other.confirm()

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"customer_id": " ", "lines": LINES, "payment_token": "t"},
            {"customer_id": "c-1", "lines": (), "payment_token": "t"},
            {"customer_id": "c-1", "lines": LINES, "payment_token": " "},
        ],
    )
    def test_invariants(self, kwargs):
        with pytest.raises(DomainValidationError):
            Order.place(**kwargs)

    def test_value_object_invariants(self):
        for build in (
            lambda: Money(-1, "USD"),
            lambda: Money(1, "usd"),
            lambda: Money(1, "USD") + Money(1, "EUR"),
            lambda: OrderLine("", 1, Money(1, "USD")),
            lambda: OrderLine("SKU-1", 0, Money(1, "USD")),
        ):
            with pytest.raises(DomainValidationError):
                build()


def make(inventory: FakeInventoryGateway | None = None):
    repository, publisher = InMemoryOrderRepository(), InMemoryEventPublisher()
    inventory = inventory or FakeInventoryGateway()
    return repository, publisher, inventory, PlaceOrderCommand(repository, inventory, publisher)


async def test_place_order_reserves_persists_then_publishes():
    repository, publisher, inventory, place = make()

    output = await place.execute(INPUT)

    assert output.status == "PENDING" and output.total_cents == 2550
    assert inventory.reserved[0][0] == output.order_id
    assert output.order_id in repository.items
    assert [e.name for e in publisher.published] == ["OrderPlaced"]


async def test_out_of_stock_leaves_no_order_and_no_event():
    repository, publisher, _, place = make(FakeInventoryGateway(OutOfStockError("SKU-1")))

    with pytest.raises(OutOfStockError):
        await place.execute(INPUT)

    assert repository.items == {} and publisher.published == []


async def test_payment_events_settle_the_order_idempotently():
    repository, publisher, _, place = make()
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


async def test_unknown_order():
    repository, publisher, _, _ = make()
    missing = str(OrderId.generate())
    with pytest.raises(OrderNotFoundError):
        await GetOrderQuery(repository).execute(missing)
    with pytest.raises(OrderNotFoundError):
        await ConfirmOrderCommand(repository, publisher).execute(missing)
    with pytest.raises(DomainValidationError):
        await GetOrderQuery(repository).execute("not-a-uuid")
