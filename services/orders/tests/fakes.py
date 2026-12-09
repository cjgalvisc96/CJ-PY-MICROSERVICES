from orders.domain.order import Order
from orders.domain.value_objects import OrderId, OrderLine


class InMemoryOrderRepository:
    def __init__(self) -> None:
        self.items: dict[str, Order] = {}

    async def get(self, order_id: OrderId) -> Order | None:
        return self.items.get(str(order_id))

    async def save(self, order: Order) -> None:
        self.items[str(order.id)] = order


class FakeInventoryGateway:
    def __init__(self, error: Exception | None = None) -> None:
        self.reserved: list[tuple[str, tuple[OrderLine, ...]]] = []
        self._error = error

    async def reserve(self, order_id: OrderId, lines: tuple[OrderLine, ...]) -> None:
        if self._error:
            raise self._error
        self.reserved.append((str(order_id), lines))
