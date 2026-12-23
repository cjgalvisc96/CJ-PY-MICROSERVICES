"""DynamoDB adapters for the inventory repositories (boto3 is sync: calls run in a thread)."""

import asyncio
from typing import Any

from botocore.exceptions import ClientError

from inventory.domain.entities import (
    Reservation,
    ReservationLine,
    ReservationStatus,
    StockItem,
)
from inventory.domain.exceptions import ConcurrentUpdateError
from inventory.domain.repositories import ReservationRepository, StockRepository


class DynamoStockRepository(StockRepository):
    def __init__(self, table: Any) -> None:
        self._table = table

    async def get(self, sku: str) -> StockItem | None:
        response = await asyncio.to_thread(self._table.get_item, Key={"sku": sku})
        item = response.get("Item")
        if item is None:
            return None
        return StockItem(
            sku=item["sku"],
            available=int(item["available"]),
            reserved=int(item.get("reserved", 0)),
            version=int(item.get("version", 0)),
        )

    async def save(self, item: StockItem) -> None:
        try:
            await asyncio.to_thread(
                self._table.put_item,
                Item={
                    "sku": item.sku,
                    "available": item.available,
                    "reserved": item.reserved,
                    "version": item.version + 1,
                },
                ConditionExpression="attribute_not_exists(sku) OR #v = :expected",
                ExpressionAttributeNames={"#v": "version"},
                ExpressionAttributeValues={":expected": item.version},
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise ConcurrentUpdateError(item.sku) from exc
            raise
        item.version += 1


class DynamoReservationRepository(ReservationRepository):
    def __init__(self, table: Any) -> None:
        self._table = table

    async def get(self, order_id: str) -> Reservation | None:
        response = await asyncio.to_thread(self._table.get_item, Key={"order_id": order_id})
        item = response.get("Item")
        if item is None:
            return None
        return Reservation(
            order_id=item["order_id"],
            lines=tuple(
                ReservationLine(line["sku"], int(line["quantity"])) for line in item["lines"]
            ),
            status=ReservationStatus(item["status"]),
        )

    async def save(self, reservation: Reservation) -> None:
        await asyncio.to_thread(
            self._table.put_item,
            Item={
                "order_id": reservation.order_id,
                "status": reservation.status.value,
                "lines": [
                    {"sku": line.sku, "quantity": line.quantity} for line in reservation.lines
                ],
            },
        )
