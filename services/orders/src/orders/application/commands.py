"""Write use cases: one class per command, each with a single ``execute``."""

from typing import TYPE_CHECKING

from orders.application.dto import OrderOutput, PlaceOrderInput
from orders.application.lookup import get_order_or_raise
from orders.domain.entities import Money, Order, OrderLine
from shopkit.observability.logging import get_logger

if TYPE_CHECKING:
    from orders.application.ports import InventoryGateway
    from orders.domain.repositories import OrderRepository
    from shopkit.domain.events import EventPublisher

logger = get_logger(__name__)


class PlaceOrderCommand:
    """Validate -> reserve stock (sync) -> persist PENDING -> announce OrderPlaced (async)."""

    def __init__(
        self,
        repository: OrderRepository,
        inventory: InventoryGateway,
        publisher: EventPublisher,
    ) -> None:
        self._repository = repository
        self._inventory = inventory
        self._publisher = publisher

    async def execute(self, data: PlaceOrderInput) -> OrderOutput:
        order = Order.place(
            customer_id=data.customer_id,
            payment_token=data.payment_token,
            lines=tuple(
                OrderLine(line.sku, line.quantity, Money(line.unit_price_cents, data.currency))
                for line in data.lines
            ),
        )
        await self._inventory.reserve(order.id, order.lines)
        await self._repository.save(order)
        await self._publisher.publish_all(order.pull_events())
        logger.info(
            "order.placed", extra={"order_id": str(order.id), "total_cents": order.total.cents}
        )
        return OrderOutput.from_entity(order)


class _SettleOrder:
    """What confirming and rejecting share: both are driven by a redeliverable payment event."""

    def __init__(self, repository: OrderRepository, publisher: EventPublisher) -> None:
        self._repository = repository
        self._publisher = publisher

    async def _commit(self, order: Order, log_event: str) -> None:
        events = order.pull_events()
        if not events:
            return  # redelivered event: state already settled
        await self._repository.save(order)
        await self._publisher.publish_all(events)
        logger.info(log_event, extra={"order_id": str(order.id)})


class ConfirmOrderCommand(_SettleOrder):
    async def execute(self, order_id: str) -> None:
        order = await get_order_or_raise(self._repository, order_id)
        order.confirm()
        await self._commit(order, "order.confirmed")


class RejectOrderCommand(_SettleOrder):
    async def execute(self, order_id: str, reason: str) -> None:
        order = await get_order_or_raise(self._repository, order_id)
        order.reject(reason)
        await self._commit(order, "order.rejected")
