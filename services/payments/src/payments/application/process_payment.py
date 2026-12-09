from dataclasses import dataclass
from logging import Logger

from payments.domain.payment import Payment
from payments.domain.repositories import PaymentRepository
from shopkit.domain import EventPublisher
from shopkit.observability.logging import get_logger


@dataclass(frozen=True, slots=True)
class ProcessPaymentInput:
    order_id: str
    amount_cents: int
    currency: str
    payment_token: str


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
        logger: Logger | None = None,
    ) -> None:
        self._repository = repository
        self._publisher = publisher
        self._approval_limit_cents = approval_limit_cents
        self._logger = logger or get_logger(__name__)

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
        self._logger.info(
            "payment.processed",
            extra={"order_id": payment.order_id, "payment_status": payment.status.value},
        )
