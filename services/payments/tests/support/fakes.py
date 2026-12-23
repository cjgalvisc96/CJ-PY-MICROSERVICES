"""In-memory fakes implementing the ports of payments."""

from payments.domain.entities import Payment
from payments.domain.repositories import PaymentRepository


class InMemoryPaymentRepository(PaymentRepository):
    def __init__(self) -> None:
        self.items: dict[str, Payment] = {}

    async def get_by_order(self, order_id: str) -> Payment | None:
        return self.items.get(order_id)

    async def save(self, payment: Payment) -> None:
        self.items[payment.order_id] = payment
