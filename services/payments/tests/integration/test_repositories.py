"""The DynamoDB repository against a fake table."""

from payments.domain.entities import Payment
from payments.infrastructure.repositories import DynamoPaymentRepository


class FakeTable:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}

    def get_item(self, Key, **_):  # noqa: N803
        item = self.items.get(Key["order_id"])
        return {"Item": dict(item)} if item else {}

    def put_item(self, Item):  # noqa: N803
        self.items[Item["order_id"]] = dict(Item)


async def test_payment_repository_round_trip():
    repository = DynamoPaymentRepository(FakeTable())
    assert await repository.get_by_order("o-1") is None
    payment = Payment.authorize(
        order_id="o-1",
        amount_cents=2550,
        currency="USD",
        payment_token="tok_declined",
        approval_limit_cents=500_000,
    )

    await repository.save(payment)
    loaded = await repository.get_by_order("o-1")

    assert loaded is not None
    assert (loaded.id, loaded.order_id) == (payment.id, "o-1")
    assert (loaded.amount_cents, loaded.currency) == (2550, "USD")
    assert (loaded.status, loaded.decline_reason) == (payment.status, "card declined by issuer")
