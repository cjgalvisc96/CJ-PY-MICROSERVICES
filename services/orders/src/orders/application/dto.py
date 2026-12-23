"""Inputs and outputs of the orders use cases — the application boundary."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from orders.domain.entities import Order


@dataclass(frozen=True, slots=True)
class OrderLineInput:
    sku: str
    quantity: int
    unit_price_cents: int


@dataclass(frozen=True, slots=True)
class PlaceOrderInput:
    customer_id: str
    currency: str
    payment_token: str
    lines: list[OrderLineInput]


@dataclass(frozen=True, slots=True)
class OrderLineOutput:
    sku: str
    quantity: int
    unit_price_cents: int


@dataclass(frozen=True, slots=True)
class OrderOutput:
    order_id: str
    customer_id: str
    status: str
    total_cents: int
    currency: str
    rejection_reason: str
    lines: list[OrderLineOutput]

    @classmethod
    def from_entity(cls, order: Order) -> OrderOutput:
        return cls(
            order_id=str(order.id),
            customer_id=order.customer_id,
            status=order.status.value,
            total_cents=order.total.cents,
            currency=order.total.currency,
            rejection_reason=order.rejection_reason,
            lines=[
                OrderLineOutput(line.sku, line.quantity, line.unit_price.cents)
                for line in order.lines
            ],
        )
