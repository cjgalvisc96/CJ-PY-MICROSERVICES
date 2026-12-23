from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from orders.domain.entities import Order, OrderId


class OrderRepository(ABC):
    """Port: persistence of Order aggregates."""

    @abstractmethod
    async def get(self, order_id: OrderId) -> Order | None: ...

    @abstractmethod
    async def save(self, order: Order) -> None: ...
