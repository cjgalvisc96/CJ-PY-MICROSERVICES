from typing import Protocol

from payments.domain.payment import Payment


class PaymentRepository(Protocol):
    async def get_by_order(self, order_id: str) -> Payment | None: ...

    async def save(self, payment: Payment) -> None: ...
