"""Inbound transports: the gRPC servicer and the event handlers, called directly."""

from inventory.application.commands import ReleaseStockCommand, ReserveStockCommand
from inventory.application.dto import StockLineInput
from inventory.application.queries import GetStockQuery
from inventory.domain.entities import StockItem
from inventory.presentation.event_handlers import build_handlers
from inventory.presentation.grpc_api import SERVICE_NAME, InventoryServicer
from shop.inventory.v1 import inventory_pb2

from ..support.fakes import InMemoryReservationRepository, InMemoryStockRepository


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


async def test_order_rejected_event_releases_stock_once():
    stock = InMemoryStockRepository(StockItem("SKU-1", available=5))
    reservations = InMemoryReservationRepository()
    await ReserveStockCommand(stock, reservations).execute("o-1", [StockLineInput("SKU-1", 2)])
    handlers = build_handlers(ReleaseStockCommand(stock, reservations))

    await handlers["OrderRejected"]({"order_id": "o-1", "reason": "declined"})
    await handlers["OrderRejected"]({"order_id": "o-1", "reason": "declined"})  # redelivery
    await handlers["OrderRejected"]({"order_id": "never-reserved"})

    assert stock.levels("SKU-1") == (5, 0)
    assert not reservations.items["o-1"].is_active
