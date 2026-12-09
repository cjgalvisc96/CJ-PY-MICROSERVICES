"""Repository ports — the domain depends on these interfaces, not on DynamoDB."""

from typing import Protocol

from inventory.domain.reservation import Reservation
from inventory.domain.stock_item import StockItem


class StockRepository(Protocol):
    async def get(self, sku: str) -> StockItem | None: ...

    async def save(self, item: StockItem) -> None:
        """Raises ConcurrentUpdateError if the item changed since it was loaded."""
        ...


class ReservationRepository(Protocol):
    async def get(self, order_id: str) -> Reservation | None: ...

    async def save(self, reservation: Reservation) -> None: ...
