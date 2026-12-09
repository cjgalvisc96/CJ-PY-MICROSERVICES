from typing import Protocol

from orders.domain.order import Order
from orders.domain.value_objects import OrderId


class OrderRepository(Protocol):
    async def get(self, order_id: OrderId) -> Order | None: ...

    async def save(self, order: Order) -> None: ...
