"""Inventory aggregates: the stock of a SKU and the units held for an order."""

from dataclasses import dataclass
from enum import StrEnum

from inventory.domain.exceptions import InsufficientStockError
from shopkit.domain.entities import AggregateRoot
from shopkit.domain.exceptions import DomainValidationError


@dataclass(eq=False)
class StockItem(AggregateRoot):
    """How many units of a SKU can still be promised to orders."""

    sku: str
    available: int
    reserved: int = 0
    version: int = 0  # optimistic-lock token, bumped by the repository on save

    def __post_init__(self) -> None:
        super().__init__()
        if not self.sku.strip():
            raise DomainValidationError("SKU must not be empty")
        if self.available < 0 or self.reserved < 0:
            raise DomainValidationError("Stock quantities must not be negative")

    def reserve(self, quantity: int) -> None:
        if quantity <= 0:
            raise DomainValidationError("Reserved quantity must be positive")
        if quantity > self.available:
            raise InsufficientStockError(self.sku, quantity, self.available)
        self.available -= quantity
        self.reserved += quantity

    def release(self, quantity: int) -> None:
        """Return previously reserved units to the sellable pool."""
        quantity = min(quantity, self.reserved)
        self.reserved -= quantity
        self.available += quantity


class ReservationStatus(StrEnum):
    ACTIVE = "ACTIVE"
    RELEASED = "RELEASED"


@dataclass(frozen=True, slots=True)
class ReservationLine:
    sku: str
    quantity: int


@dataclass(eq=False)
class Reservation(AggregateRoot):
    """The stock held for one order.

    Its id *is* the order id, which makes reserve and release naturally idempotent.
    """

    order_id: str
    lines: tuple[ReservationLine, ...]
    status: ReservationStatus = ReservationStatus.ACTIVE

    def __post_init__(self) -> None:
        super().__init__()
        if not self.order_id:
            raise DomainValidationError("A reservation needs an order id")
        if not self.lines:
            raise DomainValidationError("A reservation needs at least one line")

    @property
    def is_active(self) -> bool:
        return self.status is ReservationStatus.ACTIVE

    def release(self) -> None:
        self.status = ReservationStatus.RELEASED
