"""Integration events published by payments (EventBridge source `shop.payments`)."""

from dataclasses import dataclass

from shopkit.domain.events import DomainEvent


@dataclass(frozen=True, kw_only=True)
class PaymentAuthorized(DomainEvent):
    order_id: str
    payment_id: str
    amount_cents: int
    currency: str


@dataclass(frozen=True, kw_only=True)
class PaymentDeclined(DomainEvent):
    order_id: str
    payment_id: str
    reason: str
