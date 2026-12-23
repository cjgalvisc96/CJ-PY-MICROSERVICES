"""DynamoDB adapter for `PaymentRepository`, keyed by order id (one payment per order)."""

import asyncio
from typing import Any

from payments.domain.entities import Payment, PaymentId, PaymentStatus
from payments.domain.repositories import PaymentRepository


class DynamoPaymentRepository(PaymentRepository):
    def __init__(self, table: Any) -> None:
        self._table = table

    async def get_by_order(self, order_id: str) -> Payment | None:
        response = await asyncio.to_thread(
            self._table.get_item, Key={"order_id": order_id}, ConsistentRead=True
        )
        item = response.get("Item")
        if item is None:
            return None
        return Payment(
            id=PaymentId(item["payment_id"]),
            order_id=item["order_id"],
            amount_cents=int(item["amount_cents"]),
            currency=item["currency"],
            status=PaymentStatus(item["status"]),
            decline_reason=item.get("decline_reason", ""),
        )

    async def save(self, payment: Payment) -> None:
        await asyncio.to_thread(
            self._table.put_item,
            Item={
                "order_id": payment.order_id,
                "payment_id": str(payment.id),
                "amount_cents": payment.amount_cents,
                "currency": payment.currency,
                "status": payment.status.value,
                "decline_reason": payment.decline_reason,
            },
        )
