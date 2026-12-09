from dataclasses import dataclass
from enum import StrEnum

from shopkit.domain import DomainValidationError, EntityId


class OrderId(EntityId):
    pass


class OrderStatus(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"


@dataclass(frozen=True, slots=True)
class Money:
    """An amount in minor units (cents): no floats near money."""

    cents: int
    currency: str

    def __post_init__(self) -> None:
        if self.cents < 0:
            raise DomainValidationError("Money must not be negative")
        if len(self.currency) != 3 or not self.currency.isalpha() or not self.currency.isupper():
            raise DomainValidationError(f"Currency must be an ISO-4217 code, got {self.currency!r}")

    def __add__(self, other: Money) -> Money:
        if other.currency != self.currency:
            raise DomainValidationError("Cannot add amounts in different currencies")
        return Money(self.cents + other.cents, self.currency)

    def times(self, quantity: int) -> Money:
        return Money(self.cents * quantity, self.currency)


@dataclass(frozen=True, slots=True)
class OrderLine:
    sku: str
    quantity: int
    unit_price: Money

    def __post_init__(self) -> None:
        if not self.sku.strip():
            raise DomainValidationError("Order line needs a SKU")
        if self.quantity <= 0:
            raise DomainValidationError("Order line quantity must be positive")

    @property
    def subtotal(self) -> Money:
        return self.unit_price.times(self.quantity)
