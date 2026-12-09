"""gRPC transport for orders: translate protobuf <-> use cases, nothing else."""

from typing import Any

from orders.application.dto import OrderLineInput, OrderOutput, PlaceOrderInput
from orders.application.get_order import GetOrderQuery
from orders.application.place_order import PlaceOrderCommand
from shop.orders.v1 import orders_pb2, orders_pb2_grpc

SERVICE_NAME = orders_pb2.DESCRIPTOR.services_by_name["OrderService"].full_name


def to_proto(order: OrderOutput) -> orders_pb2.Order:
    return orders_pb2.Order(
        order_id=order.order_id,
        customer_id=order.customer_id,
        total_cents=order.total_cents,
        currency=order.currency,
        status=f"ORDER_STATUS_{order.status}",
        rejection_reason=order.rejection_reason,
        lines=[
            orders_pb2.OrderLine(
                sku=line.sku, quantity=line.quantity, unit_price_cents=line.unit_price_cents
            )
            for line in order.lines
        ],
    )


class OrderServicer(orders_pb2_grpc.OrderServiceServicer):
    def __init__(self, place_order: PlaceOrderCommand, get_order: GetOrderQuery) -> None:
        self._place_order = place_order
        self._get_order = get_order

    async def PlaceOrder(  # noqa: N802 (gRPC method name)
        self, request: orders_pb2.PlaceOrderRequest, context: Any
    ) -> orders_pb2.PlaceOrderResponse:
        order = await self._place_order.execute(
            PlaceOrderInput(
                customer_id=request.customer_id,
                currency=request.currency or "USD",
                payment_token=request.payment_token,
                lines=[
                    OrderLineInput(line.sku, line.quantity, line.unit_price_cents)
                    for line in request.lines
                ],
            )
        )
        return orders_pb2.PlaceOrderResponse(order=to_proto(order))

    async def GetOrder(  # noqa: N802
        self, request: orders_pb2.GetOrderRequest, context: Any
    ) -> orders_pb2.GetOrderResponse:
        return orders_pb2.GetOrderResponse(
            order=to_proto(await self._get_order.execute(request.order_id))
        )
