"""Inputs of the payments use cases — the application boundary."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProcessPaymentInput:
    order_id: str
    amount_cents: int
    currency: str
    payment_token: str
