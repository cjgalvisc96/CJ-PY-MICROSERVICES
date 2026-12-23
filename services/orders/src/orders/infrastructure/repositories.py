"""DynamoDB adapter for `OrderRepository` (boto3 is sync: calls run in a thread)."""

import asyncio
from typing import Any

from orders.domain.entities import Money, Order, OrderId, OrderLine, OrderStatus
from orders.domain.repositories import OrderRepository


class DynamoOrderRepository(OrderRepository):
    def __init__(self, table: Any) -> None:
        self._table = table

    async def get(self, order_id: OrderId) -> Order | None:
        response = await asyncio.to_thread(
            self._table.get_item, Key={"order_id": str(order_id)}, ConsistentRead=True
        )
        item = response.get("Item")
        if item is None:
            return None
        currency = item["currency"]
        return Order(
            id=OrderId(item["order_id"]),
            customer_id=item["customer_id"],
            status=OrderStatus(item["status"]),
            rejection_reason=item.get("rejection_reason", ""),
            lines=tuple(
                OrderLine(
                    line["sku"],
                    int(line["quantity"]),
                    Money(int(line["unit_price_cents"]), currency),
                )
                for line in item["lines"]
            ),
        )

    async def save(self, order: Order) -> None:
        await asyncio.to_thread(
            self._table.put_item,
            Item={
                "order_id": str(order.id),
                "customer_id": order.customer_id,
                "status": order.status.value,
                "rejection_reason": order.rejection_reason,
                "currency": order.total.currency,
                "total_cents": order.total.cents,
                "lines": [
                    {
                        "sku": line.sku,
                        "quantity": line.quantity,
                        "unit_price_cents": line.unit_price.cents,
                    }
                    for line in order.lines
                ],
            },
        )
