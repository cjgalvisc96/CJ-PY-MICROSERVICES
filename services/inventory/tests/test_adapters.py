"""Adapters against hand-rolled fakes of their SDKs: DynamoDB table and gRPC context."""

import pytest
from botocore.exceptions import ClientError

from inventory.application.get_stock import GetStockQuery
from inventory.application.reserve_stock import ReserveStockCommand
from inventory.domain.exceptions import ConcurrentUpdateError
from inventory.domain.reservation import Reservation, ReservationLine
from inventory.domain.stock_item import StockItem
from inventory.infrastructure.dynamo import DynamoReservationRepository, DynamoStockRepository
from inventory.presentation.grpc_api import SERVICE_NAME, InventoryServicer
from shop.inventory.v1 import inventory_pb2

from .fakes import InMemoryReservationRepository, InMemoryStockRepository


class FakeTable:
    """Enough of a DynamoDB table to honour the version condition used by the repository."""

    def __init__(self, key: str) -> None:
        self._key = key
        self.items: dict[str, dict] = {}

    def get_item(self, Key, **_):  # noqa: N803
        item = self.items.get(Key[self._key])
        return {"Item": dict(item)} if item else {}

    def put_item(self, Item, **kwargs):  # noqa: N803
        current = self.items.get(Item[self._key])
        expected = kwargs.get("ExpressionAttributeValues", {}).get(":expected")
        if current and expected is not None and current["version"] != expected:
            raise ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, "PutItem")
        self.items[Item[self._key]] = dict(Item)


async def test_stock_repository_round_trip_and_optimistic_lock():
    repository = DynamoStockRepository(FakeTable("sku"))
    assert await repository.get("SKU-1") is None

    await repository.save(StockItem("SKU-1", available=5))
    first, second = await repository.get("SKU-1"), await repository.get("SKU-1")
    assert first is not None and second is not None
    first.reserve(1)
    await repository.save(first)

    second.reserve(1)
    with pytest.raises(ConcurrentUpdateError):
        await repository.save(second)  # stale version


async def test_stock_repository_propagates_other_errors():
    class Broken(FakeTable):
        def put_item(self, Item, **kwargs):  # noqa: N803
            raise ClientError({"Error": {"Code": "ThrottlingException"}}, "PutItem")

    with pytest.raises(ClientError):
        await DynamoStockRepository(Broken("sku")).save(StockItem("SKU-1", available=1))


async def test_reservation_repository_round_trip():
    repository = DynamoReservationRepository(FakeTable("order_id"))
    assert await repository.get("o-1") is None

    reservation = Reservation("o-1", (ReservationLine("SKU-1", 2),))
    reservation.release()
    await repository.save(reservation)

    loaded = await repository.get("o-1")
    assert loaded is not None
    assert (loaded.lines, loaded.is_active) == ((ReservationLine("SKU-1", 2),), False)


async def test_grpc_servicer_translates_to_use_cases():
    stock = InMemoryStockRepository(StockItem("SKU-1", available=5))
    servicer = InventoryServicer(
        ReserveStockCommand(stock, InMemoryReservationRepository()), GetStockQuery(stock)
    )

    reserved = await servicer.ReserveStock(
        inventory_pb2.ReserveStockRequest(
            order_id="o-1", lines=[inventory_pb2.StockLine(sku="SKU-1", quantity=2)]
        ),
        None,
    )
    stock_response = await servicer.GetStock(inventory_pb2.GetStockRequest(sku="SKU-1"), None)

    assert reserved.reservation_id == "o-1"
    assert (stock_response.available, stock_response.reserved) == (3, 2)
    assert SERVICE_NAME == "shop.inventory.v1.InventoryService"
