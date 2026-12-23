import pytest

from orders.domain.entities import Money, Order, OrderLine, OrderStatus
from shopkit.domain.exceptions import ConflictError, DomainValidationError

LINES = (OrderLine("SKU-1", 2, Money(1000, "USD")), OrderLine("SKU-2", 1, Money(550, "USD")))


class TestOrder:
    def test_place_computes_total_and_records_order_placed(self):
        order = Order.place(customer_id="c-1", lines=LINES, payment_token="tok_visa")

        assert order.status is OrderStatus.PENDING
        assert order.total == Money(2550, "USD")
        (event,) = order.pull_events()
        assert event.payload() == {
            "order_id": str(order.id),
            "customer_id": "c-1",
            "total_cents": 2550,
            "currency": "USD",
            "payment_token": "tok_visa",
        }

    def test_confirm_and_reject_are_idempotent_but_exclusive(self):
        order = Order.place(customer_id="c-1", lines=LINES, payment_token="t")
        order.pull_events()
        order.confirm()
        order.confirm()
        assert [e.name for e in order.pull_events()] == ["OrderConfirmed"]
        with pytest.raises(ConflictError):
            order.reject("late decline")

        other = Order.place(customer_id="c-1", lines=LINES, payment_token="t")
        other.pull_events()
        other.reject("card declined")
        other.reject("card declined")
        assert [e.name for e in other.pull_events()] == ["OrderRejected"]
        assert other.rejection_reason == "card declined"
        with pytest.raises(ConflictError):
            other.confirm()

    @pytest.mark.parametrize(
        "kwargs",
        [
            {"customer_id": " ", "lines": LINES, "payment_token": "t"},
            {"customer_id": "c-1", "lines": (), "payment_token": "t"},
            {"customer_id": "c-1", "lines": LINES, "payment_token": " "},
        ],
    )
    def test_invariants(self, kwargs):
        with pytest.raises(DomainValidationError):
            Order.place(**kwargs)

    def test_value_object_invariants(self):
        for build in (
            lambda: Money(-1, "USD"),
            lambda: Money(1, "usd"),
            lambda: Money(1, "USD") + Money(1, "EUR"),
            lambda: OrderLine("", 1, Money(1, "USD")),
            lambda: OrderLine("SKU-1", 0, Money(1, "USD")),
        ):
            with pytest.raises(DomainValidationError):
                build()
