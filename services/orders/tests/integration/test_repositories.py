"""The DynamoDB repository against a fake table."""

from orders.domain.entities import Money, Order, OrderLine
from orders.infrastructure.repositories import DynamoOrderRepository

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
