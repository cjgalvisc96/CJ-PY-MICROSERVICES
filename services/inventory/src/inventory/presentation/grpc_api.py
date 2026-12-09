"""gRPC transport for inventory: translate protobuf <-> use cases, nothing else."""

from typing import Any

from inventory.application.dto import StockLineInput
from inventory.application.get_stock import GetStockQuery
from inventory.application.reserve_stock import ReserveStockCommand
from shop.inventory.v1 import inventory_pb2, inventory_pb2_grpc

SERVICE_NAME = inventory_pb2.DESCRIPTOR.services_by_name["InventoryService"].full_name


class InventoryServicer(inventory_pb2_grpc.InventoryServiceServicer):
    def __init__(self, reserve_stock: ReserveStockCommand, get_stock: GetStockQuery) -> None:
        self._reserve_stock = reserve_stock
        self._get_stock = get_stock

    async def ReserveStock(  # noqa: N802 (gRPC method name)
        self, request: inventory_pb2.ReserveStockRequest, context: Any
    ) -> inventory_pb2.ReserveStockResponse:
        reservation_id = await self._reserve_stock.execute(
            request.order_id, [StockLineInput(line.sku, line.quantity) for line in request.lines]
        )
        return inventory_pb2.ReserveStockResponse(reservation_id=reservation_id)

    async def GetStock(  # noqa: N802
        self, request: inventory_pb2.GetStockRequest, context: Any
    ) -> inventory_pb2.GetStockResponse:
        stock = await self._get_stock.execute(request.sku)
        return inventory_pb2.GetStockResponse(
            sku=stock.sku, available=stock.available, reserved=stock.reserved
        )
