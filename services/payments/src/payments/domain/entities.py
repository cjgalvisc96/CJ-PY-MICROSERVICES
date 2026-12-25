"""Payment aggregate: the authorization decision for one order."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from payments.domain.events import PaymentAuthorized, PaymentDeclined
from shopkit.domain.entities import AggregateRoot, EntityId
from shopkit.domain.exceptions import DomainValidationError

if TYPE_CHECKING:
    from shopkit.domain.events import DomainEvent

# Test tokens the card vault always refuses; a prefix, not a credential.
DECLINED_TOKEN_PREFIX = "tok_declined"  # nosec B105


class PaymentId(EntityId):
    """Identity of a Payment: ``payment-<uuid>``."""

    prefix = "payment"


class PaymentStatus(StrEnum):
    AUTHORIZED = "AUTHORIZED"
    DECLINED = "DECLINED"


@dataclass(eq=False)
class Payment(AggregateRoot):
    id: PaymentId
    order_id: str
    amount_cents: int
    currency: str
    status: PaymentStatus
    decline_reason: str = ""

    def __post_init__(self) -> None:
        super().__init__()

    @classmethod
    def authorize(
        cls,
        *,
        order_id: str,
        amount_cents: int,
        currency: str,
        payment_token: str,
        approval_limit_cents: int,
    ) -> Payment:
        if not order_id:
            raise DomainValidationError("A payment needs an order id")
        if amount_cents <= 0:
            raise DomainValidationError("A payment amount must be positive")
        reason = ""
        if payment_token.startswith(DECLINED_TOKEN_PREFIX):
            reason = "card declined by issuer"
        elif amount_cents > approval_limit_cents:
            reason = "amount exceeds approval limit"
        return cls(
            id=PaymentId.generate(),
            order_id=order_id,
            amount_cents=amount_cents,
            currency=currency,
            status=PaymentStatus.DECLINED if reason else PaymentStatus.AUTHORIZED,
            decline_reason=reason,
        )

    def outcome_event(self) -> DomainEvent:
        """Derived from state, so a redelivered request can re-announce the same outcome."""
        if self.status is PaymentStatus.AUTHORIZED:
            return PaymentAuthorized(
                order_id=self.order_id,
                payment_id=str(self.id),
                amount_cents=self.amount_cents,
                currency=self.currency,
            )
        return PaymentDeclined(
            order_id=self.order_id, payment_id=str(self.id), reason=self.decline_reason
        )
