"""The event handler and the use case behind it, called directly."""

from payments.application.commands import ProcessPaymentCommand
from payments.presentation.event_handlers import build_handlers
from shopkit.messaging.in_memory import InMemoryEventPublisher

from ..support.fakes import InMemoryPaymentRepository


async def test_order_placed_is_charged_once_but_announced_every_time():
    repository, publisher = InMemoryPaymentRepository(), InMemoryEventPublisher()
    command = ProcessPaymentCommand(repository, publisher, 500_000)
    handlers = build_handlers(command)
    event = {"order_id": "o-1", "total_cents": 2550, "currency": "USD", "payment_token": "tok_visa"}

    await handlers["OrderPlaced"](event)
    first_payment_id = str(repository.items["o-1"].id)
    await handlers["OrderPlaced"](event)  # redelivery

    assert str(repository.items["o-1"].id) == first_payment_id
    assert [e.name for e in publisher.published] == ["PaymentAuthorized", "PaymentAuthorized"]
    assert {e.payload()["payment_id"] for e in publisher.published} == {first_payment_id}
