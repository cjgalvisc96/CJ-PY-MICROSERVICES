"""Write use cases: one class per command, each with a single ``execute``."""

from typing import TYPE_CHECKING

from payments.domain.entities import Payment
from shopkit.observability.logging import get_logger

if TYPE_CHECKING:
    from payments.application.dto import ProcessPaymentInput
    from payments.domain.repositories import PaymentRepository
    from shopkit.domain.events import EventPublisher

logger = get_logger(__name__)


class ProcessPaymentCommand:
    """Decide once per order, announce the outcome every time we are asked.

    A redelivered OrderPlaced never charges twice (the stored decision wins), but it does
    re-publish the outcome, which covers a crash between `save` and `publish`.
    """

    def __init__(
        self,
        repository: PaymentRepository,
        publisher: EventPublisher,
        approval_limit_cents: int,
    ) -> None:
        self._repository = repository
        self._publisher = publisher
        self._approval_limit_cents = approval_limit_cents

    async def execute(self, data: ProcessPaymentInput) -> None:
        payment = await self._repository.get_by_order(data.order_id)
        if payment is None:
            payment = Payment.authorize(
                order_id=data.order_id,
                amount_cents=data.amount_cents,
                currency=data.currency,
                payment_token=data.payment_token,
                approval_limit_cents=self._approval_limit_cents,
            )
            await self._repository.save(payment)
        await self._publisher.publish_all([payment.outcome_event()])
        logger.info(
            "payment.processed",
            extra={"order_id": payment.order_id, "payment_status": payment.status.value},
        )
