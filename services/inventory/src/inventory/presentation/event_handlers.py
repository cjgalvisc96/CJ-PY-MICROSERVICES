"""Integration events inventory reacts to (EventBridge rule -> SQS -> here)."""

from typing import Any

from inventory.application.release_stock import ReleaseStockCommand
from shopkit.messaging.sqs import EventHandler


def build_handlers(release_stock: ReleaseStockCommand) -> dict[str, EventHandler]:
    async def on_order_rejected(data: dict[str, Any]) -> None:
        await release_stock.execute(data["order_id"])

    return {"OrderRejected": on_order_rejected}
