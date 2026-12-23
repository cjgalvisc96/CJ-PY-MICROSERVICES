"""Integration events published by orders (EventBridge source `shop.orders`).

These payloads are a public contract: add fields, never rename or remove them.
"""

from dataclasses import dataclass

from shopkit.domain.events import DomainEvent


@dataclass(frozen=True, kw_only=True)
class OrderPlaced(DomainEvent):
    order_id: str
    customer_id: str
    total_cents: int
    currency: str
    payment_token: str


@dataclass(frozen=True, kw_only=True)
class OrderConfirmed(DomainEvent):
    order_id: str


@dataclass(frozen=True, kw_only=True)
class OrderRejected(DomainEvent):
    order_id: str
    reason: str
