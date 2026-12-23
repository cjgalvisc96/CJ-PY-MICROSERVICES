"""Integration events payments reacts to (EventBridge rule -> SQS -> here)."""

from typing import Any

from payments.application.commands import ProcessPaymentCommand
from payments.application.dto import ProcessPaymentInput
from shopkit.messaging.sqs import EventHandler


def build_handlers(process_payment: ProcessPaymentCommand) -> dict[str, EventHandler]:
    async def on_order_placed(data: dict[str, Any]) -> None:
        await process_payment.execute(
            ProcessPaymentInput(
                order_id=data["order_id"],
                amount_cents=int(data["total_cents"]),
                currency=data["currency"],
                payment_token=data["payment_token"],
            )
        )

    return {"OrderPlaced": on_order_placed}
