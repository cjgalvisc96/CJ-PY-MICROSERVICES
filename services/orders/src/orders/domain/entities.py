"""Order aggregate root.

Lifecycle: PENDING (stock reserved, payment requested) -> CONFIRMED | REJECTED. Both transitions
are idempotent because the payment outcome arrives over an at-least-once event channel.
"""

from dataclasses import dataclass, field
from enum import StrEnum
from functools import reduce

from orders.domain.events import OrderConfirmed, OrderPlaced, OrderRejected
from shopkit.domain.entities import AggregateRoot, EntityId
from shopkit.domain.exceptions import ConflictError, DomainValidationError


class OrderId(EntityId):
    """Identity of an Order: ``order-<uuid>``."""

    prefix = "order"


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


@dataclass(eq=False)
class Order(AggregateRoot):
    id: OrderId
    customer_id: str
    lines: tuple[OrderLine, ...]
    status: OrderStatus = OrderStatus.PENDING
    rejection_reason: str = ""
    total: Money = field(init=False)

    def __post_init__(self) -> None:
        super().__init__()
        if not self.customer_id.strip():
            raise DomainValidationError("An order needs a customer")
        if not self.lines:
            raise DomainValidationError("An order needs at least one line")
        self.total = reduce(
            lambda acc, line: acc + line.subtotal, self.lines[1:], self.lines[0].subtotal
        )

    @classmethod
    def place(
        cls,
        *,
        customer_id: str,
        lines: tuple[OrderLine, ...],
        payment_token: str,
        order_id: OrderId | None = None,
    ) -> Order:
        if not payment_token.strip():
            raise DomainValidationError("An order needs a payment token")
        order = cls(id=order_id or OrderId.generate(), customer_id=customer_id, lines=lines)
        order.record_event(
            OrderPlaced(
                order_id=str(order.id),
                customer_id=customer_id,
                total_cents=order.total.cents,
                currency=order.total.currency,
                payment_token=payment_token,
            )
        )
        return order

    def confirm(self) -> None:
        if self.status is OrderStatus.CONFIRMED:
            return
        if self.status is OrderStatus.REJECTED:
            raise ConflictError(f"Order {self.id} was rejected and cannot be confirmed")
        self.status = OrderStatus.CONFIRMED
        self.record_event(OrderConfirmed(order_id=str(self.id)))

    def reject(self, reason: str) -> None:
        if self.status is OrderStatus.REJECTED:
            return
        if self.status is OrderStatus.CONFIRMED:
            raise ConflictError(f"Order {self.id} is confirmed and cannot be rejected")
        self.status = OrderStatus.REJECTED
        self.rejection_reason = reason
        self.record_event(OrderRejected(order_id=str(self.id), reason=reason))
