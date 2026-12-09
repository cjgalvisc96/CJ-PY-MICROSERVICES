"""Integration events orders reacts to (EventBridge rule -> SQS -> here)."""

from typing import Any

from orders.application.settle_order import ConfirmOrderCommand, RejectOrderCommand
from shopkit.messaging.sqs import EventHandler


def build_handlers(
    confirm_order: ConfirmOrderCommand, reject_order: RejectOrderCommand
) -> dict[str, EventHandler]:
    async def on_payment_authorized(data: dict[str, Any]) -> None:
        await confirm_order.execute(data["order_id"])

    async def on_payment_declined(data: dict[str, Any]) -> None:
        await reject_order.execute(data["order_id"], data.get("reason", "payment declined"))

    return {"PaymentAuthorized": on_payment_authorized, "PaymentDeclined": on_payment_declined}
