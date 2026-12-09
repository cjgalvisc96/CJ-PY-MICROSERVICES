import pytest

from payments.application.process_payment import ProcessPaymentCommand
from payments.domain.payment import Payment, PaymentStatus
from payments.infrastructure.dynamo import DynamoPaymentRepository
from payments.presentation.event_handlers import build_handlers
from shopkit.domain import DomainValidationError
from shopkit.messaging.in_memory import InMemoryEventPublisher


class FakeTable:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}

    def get_item(self, Key, **_):  # noqa: N803
        item = self.items.get(Key["order_id"])
        return {"Item": dict(item)} if item else {}

    def put_item(self, Item):  # noqa: N803
        self.items[Item["order_id"]] = dict(Item)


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
            "payment_id": payment.payment_id,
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


async def test_order_placed_is_charged_once_but_announced_every_time():
    table, publisher = FakeTable(), InMemoryEventPublisher()
    command = ProcessPaymentCommand(DynamoPaymentRepository(table), publisher, 500_000)
    handlers = build_handlers(command)
    event = {"order_id": "o-1", "total_cents": 2550, "currency": "USD", "payment_token": "tok_visa"}

    await handlers["OrderPlaced"](event)
    first_payment_id = table.items["o-1"]["payment_id"]
    await handlers["OrderPlaced"](event)  # redelivery

    assert table.items["o-1"]["payment_id"] == first_payment_id
    assert [e.name for e in publisher.published] == ["PaymentAuthorized", "PaymentAuthorized"]
    assert {e.payload()["payment_id"] for e in publisher.published} == {first_payment_id}
