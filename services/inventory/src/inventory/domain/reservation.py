"""Reservation aggregate: the stock held for one order. Its id *is* the order id, which makes
reserve and release naturally idempotent."""

from dataclasses import dataclass
from enum import StrEnum

from shopkit.domain import AggregateRoot, DomainValidationError


class ReservationStatus(StrEnum):
    ACTIVE = "ACTIVE"
    RELEASED = "RELEASED"


@dataclass(frozen=True, slots=True)
class ReservationLine:
    sku: str
    quantity: int


@dataclass(eq=False)
class Reservation(AggregateRoot):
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
