import pytest

from payments.domain.entities import Payment, PaymentStatus
from shopkit.domain.exceptions import DomainValidationError


def authorize(**overrides) -> Payment:
    arguments = {
        "order_id": "o-1",
        "amount_cents": 2550,
        "currency": "USD",
        "payment_token": "tok_visa",
        "approval_limit_cents": 500_000,
    }
    return Payment.authorize(**(arguments | overrides))


class TestPayment:
    def test_authorized(self):
        payment = authorize()
        assert payment.status is PaymentStatus.AUTHORIZED
        assert payment.outcome_event().payload() == {
            "order_id": "o-1",
            "payment_id": str(payment.id),
            "amount_cents": 2550,
            "currency": "USD",
        }

    @pytest.mark.parametrize(
        ("overrides", "reason"),
        [
            ({"payment_token": "tok_declined_insufficient_funds"}, "card declined by issuer"),
            ({"amount_cents": 500_001}, "amount exceeds approval limit"),
        ],
    )
    def test_declined(self, overrides, reason):
        payment = authorize(**overrides)
        event = payment.outcome_event()
        assert payment.status is PaymentStatus.DECLINED
        assert (event.name, event.payload()["reason"]) == ("PaymentDeclined", reason)

    @pytest.mark.parametrize("overrides", [{"order_id": ""}, {"amount_cents": 0}])
    def test_invariants(self, overrides):
        with pytest.raises(DomainValidationError):
            authorize(**overrides)
