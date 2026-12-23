"""The journeys against an in-process fake of the orders API (no cluster needed)."""

import grpc
import pytest

from cuj.check import main, run_all
from cuj.journeys import JourneyError, checkout, declined_payment
from shop.orders.v1 import orders_pb2, orders_pb2_grpc
from shopkit.context import TRANSACTION_ID_HEADER


class FakeOrders(orders_pb2_grpc.OrderServiceServicer):
    """Settles an order on the Nth GetOrder poll, like the real saga does asynchronously."""

    def __init__(self, settle_as: int | None, after_polls: int = 2, placed_as: int = 1) -> None:
        self._settle_as = settle_as
        self._placed_as = placed_as
        self._after_polls = after_polls
        self._polls = 0
        self.transaction_ids: set[str] = set()

    async def PlaceOrder(self, request, context):  # noqa: N802
        self.transaction_ids.add(dict(context.invocation_metadata())[TRANSACTION_ID_HEADER])
        return orders_pb2.PlaceOrderResponse(
            order=orders_pb2.Order(order_id="o-1", status=self._placed_as)
        )

    async def GetOrder(self, request, context):  # noqa: N802
        self.transaction_ids.add(dict(context.invocation_metadata())[TRANSACTION_ID_HEADER])
        self._polls += 1
        settled = self._settle_as is not None and self._polls >= self._after_polls
        status = self._settle_as if settled else orders_pb2.ORDER_STATUS_PENDING
        return orders_pb2.GetOrderResponse(order=orders_pb2.Order(order_id="o-1", status=status))


@pytest.fixture
async def orders_api():
    servers = []

    async def start(servicer: FakeOrders) -> grpc.aio.Channel:
        server = grpc.aio.server()
        port = server.add_insecure_port("127.0.0.1:0")
        orders_pb2_grpc.add_OrderServiceServicer_to_server(servicer, server)
        await server.start()
        servers.append(server)
        return grpc.aio.insecure_channel(f"127.0.0.1:{port}")

    yield start
    for server in servers:
        await server.stop(grace=None)


async def test_checkout_confirms_under_one_transaction_id(orders_api):
    servicer = FakeOrders(orders_pb2.ORDER_STATUS_CONFIRMED)

    result = await checkout(await orders_api(servicer))

    assert (result.journey, result.order_id) == ("checkout", "o-1")
    assert servicer.transaction_ids == {result.transaction_id}


async def test_declined_payment_expects_a_rejection(orders_api):
    result = await declined_payment(await orders_api(FakeOrders(orders_pb2.ORDER_STATUS_REJECTED)))
    assert result.journey == "declined_payment"


async def test_wrong_outcome_fails_the_journey(orders_api):
    with pytest.raises(JourneyError, match="settled as"):
        await checkout(await orders_api(FakeOrders(orders_pb2.ORDER_STATUS_REJECTED)))


async def test_never_settling_fails_the_journey(orders_api):
    with pytest.raises(JourneyError, match="still PENDING"):
        await checkout(await orders_api(FakeOrders(None)), settle_timeout=0.6)


async def test_order_not_accepted_as_pending_fails_the_journey(orders_api):
    servicer = FakeOrders(None, placed_as=orders_pb2.ORDER_STATUS_REJECTED)
    with pytest.raises(JourneyError, match="expected a PENDING order"):
        await checkout(await orders_api(servicer))


@pytest.fixture
async def orders_target():
    """A fake orders API on a real port; yields (start, target) for `cuj-check`."""
    server = grpc.aio.server()
    port = server.add_insecure_port("127.0.0.1:0")

    async def start(servicer: FakeOrders) -> str:
        orders_pb2_grpc.add_OrderServiceServicer_to_server(servicer, server)
        await server.start()
        return f"127.0.0.1:{port}"

    yield start
    await server.stop(grace=None)


async def test_check_reports_every_failed_journey(orders_target, capsys):
    # Always CONFIRMED: checkout passes, declined_payment (which expects REJECTED) fails.
    target = await orders_target(FakeOrders(orders_pb2.ORDER_STATUS_CONFIRMED, after_polls=1))

    failures = await run_all(target)

    assert [failure.split(":")[0] for failure in failures] == ["declined_payment"]
    output = capsys.readouterr().out
    assert "PASS checkout" in output and "FAIL declined_payment" in output


async def test_check_reports_an_unreachable_service():
    failures = await run_all("127.0.0.1:1")
    assert len(failures) == 2


def test_check_exit_code_is_the_gate(monkeypatch):
    monkeypatch.setenv("ORDERS_TARGET", "127.0.0.1:1")
    with pytest.raises(SystemExit) as exit_info:
        main()
    assert exit_info.value.code == 1
