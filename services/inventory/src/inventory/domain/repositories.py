"""Repository ports — the domain depends on these interfaces, not on DynamoDB."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from inventory.domain.entities import Reservation, StockItem


class StockRepository(ABC):
    @abstractmethod
    async def get(self, sku: str) -> StockItem | None: ...

    @abstractmethod
    async def save(self, item: StockItem) -> None:
        """Raises ConcurrentUpdateError if the item changed since it was loaded."""


class ReservationRepository(ABC):
    @abstractmethod
    async def get(self, order_id: str) -> Reservation | None: ...

    @abstractmethod
    async def save(self, reservation: Reservation) -> None: ...
