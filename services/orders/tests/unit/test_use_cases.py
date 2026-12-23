import pytest

from orders.application.commands import ConfirmOrderCommand, PlaceOrderCommand
from orders.application.dto import OrderLineInput, PlaceOrderInput
from orders.application.queries import GetOrderQuery
from orders.domain.entities import OrderId
from orders.domain.exceptions import OrderNotFoundError, OutOfStockError
from shopkit.domain.exceptions import DomainValidationError
from shopkit.messaging.in_memory import InMemoryEventPublisher

from ..support.fakes import FakeInventoryGateway, InMemoryOrderRepository

INPUT = PlaceOrderInput(
    customer_id="c-1",
    currency="USD",
    payment_token="tok_visa",
    lines=[OrderLineInput("SKU-1", 2, 1000), OrderLineInput("SKU-2", 1, 550)],
)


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


async def test_unknown_order():
    repository, publisher, _, _ = make()
    missing = str(OrderId.generate())
    with pytest.raises(OrderNotFoundError):
        await GetOrderQuery(repository).execute(missing)
    with pytest.raises(OrderNotFoundError):
        await ConfirmOrderCommand(repository, publisher).execute(missing)
    with pytest.raises(DomainValidationError):
        await GetOrderQuery(repository).execute("not-an-id")
