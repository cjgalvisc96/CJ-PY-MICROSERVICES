from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from payments.domain.entities import Payment


class PaymentRepository(ABC):
    """Port: persistence of Payment aggregates, one per order."""

    @abstractmethod
    async def get_by_order(self, order_id: str) -> Payment | None: ...

    @abstractmethod
    async def save(self, payment: Payment) -> None: ...
