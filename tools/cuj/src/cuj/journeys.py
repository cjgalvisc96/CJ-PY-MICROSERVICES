"""Critical user journeys (CUJs), written once.

The same coroutines back the release gate (`cuj-check`, run by `task test:cuj`) and the in-cluster
synthetic prober (`cuj-prober`, which feeds the CUJ SLO). A journey either returns or raises
`JourneyError`; anything else is a bug in the journey itself.
"""

import asyncio
import time
from dataclasses import dataclass

import grpc
from opentelemetry import context as otel_context

from shop.orders.v1 import orders_pb2, orders_pb2_grpc
from shopkit.context import TRANSACTION_ID_HEADER, new_transaction_id, with_transaction_id

PENDING = orders_pb2.ORDER_STATUS_PENDING
CONFIRMED = orders_pb2.ORDER_STATUS_CONFIRMED
REJECTED = orders_pb2.ORDER_STATUS_REJECTED

# Test cards: the payments service declines every token that starts with "tok_declined".
ACCEPTED_CARD = "tok_visa"
DECLINED_CARD = "tok_declined_insufficient_funds"


class JourneyError(AssertionError):
    pass


@dataclass(frozen=True, slots=True)
class JourneyResult:
    journey: str
    transaction_id: str
    order_id: str
    seconds: float


async def _place_and_settle(
    channel: grpc.aio.Channel,
    *,
    journey: str,
    request: orders_pb2.PlaceOrderRequest,
    expected_status: int,
    settle_timeout: float,
) -> JourneyResult:
    transaction_id = new_transaction_id()
    # In baggage too, so the journey's own client spans carry the id when it runs instrumented.
    token = otel_context.attach(with_transaction_id(transaction_id))
    try:
        return await _run(
            channel,
            journey=journey,
            request=request,
            expected_status=expected_status,
            settle_timeout=settle_timeout,
            transaction_id=transaction_id,
        )
    finally:
        otel_context.detach(token)


async def _run(
    channel: grpc.aio.Channel,
    *,
    journey: str,
    request: orders_pb2.PlaceOrderRequest,
    expected_status: int,
    settle_timeout: float,
    transaction_id: str,
) -> JourneyResult:
    stub = orders_pb2_grpc.OrderServiceStub(channel)
    metadata = ((TRANSACTION_ID_HEADER, transaction_id),)
    started = time.perf_counter()

    placed = (await stub.PlaceOrder(request, metadata=metadata, timeout=5)).order
    if placed.status != PENDING:
        raise JourneyError(f"{journey}: expected a PENDING order, got status {placed.status}")

    deadline = started + settle_timeout
    while time.perf_counter() < deadline:
        order = (
            await stub.GetOrder(
                orders_pb2.GetOrderRequest(order_id=placed.order_id), metadata=metadata, timeout=5
            )
        ).order
        if order.status != PENDING:
            if order.status != expected_status:
                raise JourneyError(
                    f"{journey}: order {order.order_id} settled as {order.status}, "
                    f"expected {expected_status} (transaction {transaction_id})"
                )
            return JourneyResult(
                journey, transaction_id, order.order_id, time.perf_counter() - started
            )
        await asyncio.sleep(0.25)
    raise JourneyError(
        f"{journey}: order {placed.order_id} still PENDING after {settle_timeout}s "
        f"(transaction {transaction_id})"
    )


async def checkout(
    channel: grpc.aio.Channel, *, sku: str = "SKU-COFFEE", settle_timeout: float = 15.0
) -> JourneyResult:
    """CUJ-1: a customer places an order and it is confirmed (stock reserved, payment taken)."""
    return await _place_and_settle(
        channel,
        journey="checkout",
        request=orders_pb2.PlaceOrderRequest(
            customer_id="cuj-prober",
            currency="USD",
            payment_token=ACCEPTED_CARD,
            lines=[orders_pb2.OrderLine(sku=sku, quantity=1, unit_price_cents=1250)],
        ),
        expected_status=CONFIRMED,
        settle_timeout=settle_timeout,
    )


async def declined_payment(
    channel: grpc.aio.Channel, *, sku: str = "SKU-COFFEE", settle_timeout: float = 15.0
) -> JourneyResult:
    """CUJ-2: a declined card rejects the order (and the saga releases its stock)."""
    return await _place_and_settle(
        channel,
        journey="declined_payment",
        request=orders_pb2.PlaceOrderRequest(
            customer_id="cuj-prober",
            currency="USD",
            payment_token=DECLINED_CARD,
            lines=[orders_pb2.OrderLine(sku=sku, quantity=1, unit_price_cents=1250)],
        ),
        expected_status=REJECTED,
        settle_timeout=settle_timeout,
    )


JOURNEYS = {"checkout": checkout, "declined_payment": declined_payment}
