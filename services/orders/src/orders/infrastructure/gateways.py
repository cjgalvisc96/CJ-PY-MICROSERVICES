"""gRPC adapter for the `InventoryGateway` port (anti-corruption layer towards inventory)."""

import grpc

from orders.application.ports import InventoryGateway
from orders.domain.entities import OrderId, OrderLine
from orders.domain.exceptions import OutOfStockError
from shop.inventory.v1 import inventory_pb2, inventory_pb2_grpc
from shopkit.domain.exceptions import DependencyError, DomainValidationError


class GrpcInventoryGateway(InventoryGateway):
    def __init__(self, channel: grpc.aio.Channel, *, timeout_seconds: float = 2.0) -> None:
        self._stub = inventory_pb2_grpc.InventoryServiceStub(channel)
        self._timeout = timeout_seconds

    async def reserve(self, order_id: OrderId, lines: tuple[OrderLine, ...]) -> None:
        request = inventory_pb2.ReserveStockRequest(
            order_id=str(order_id),
            lines=[inventory_pb2.StockLine(sku=line.sku, quantity=line.quantity) for line in lines],
        )
        try:
            await self._stub.ReserveStock(request, timeout=self._timeout)
        except grpc.aio.AioRpcError as exc:
            code, details = exc.code(), exc.details() or ""
            if code is grpc.StatusCode.FAILED_PRECONDITION:
                raise OutOfStockError(details) from exc
            if code in (grpc.StatusCode.NOT_FOUND, grpc.StatusCode.INVALID_ARGUMENT):
                raise DomainValidationError(details) from exc
            raise DependencyError(f"inventory unavailable: {code.name}") from exc
