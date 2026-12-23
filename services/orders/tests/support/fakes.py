"""In-memory fakes implementing the ports of orders."""

from orders.application.ports import InventoryGateway
from orders.domain.entities import Order, OrderId, OrderLine
from orders.domain.repositories import OrderRepository


class InMemoryOrderRepository(OrderRepository):
    def __init__(self) -> None:
        self.items: dict[str, Order] = {}

    async def get(self, order_id: OrderId) -> Order | None:
        return self.items.get(str(order_id))

    async def save(self, order: Order) -> None:
        self.items[str(order.id)] = order


class FakeInventoryGateway(InventoryGateway):
    def __init__(self, error: Exception | None = None) -> None:
        self.reserved: list[tuple[str, tuple[OrderLine, ...]]] = []
        self._error = error

    async def reserve(self, order_id: OrderId, lines: tuple[OrderLine, ...]) -> None:
        if self._error:
            raise self._error
        self.reserved.append((str(order_id), lines))
