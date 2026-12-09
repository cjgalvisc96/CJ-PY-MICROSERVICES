"""Use cases driven by the payment outcome events."""

from logging import Logger

from orders.domain.exceptions import OrderNotFoundError
from orders.domain.order import Order
from orders.domain.repositories import OrderRepository
from orders.domain.value_objects import OrderId
from shopkit.domain import EventPublisher
from shopkit.observability.logging import get_logger


class _SettleOrder:
    def __init__(
        self,
        repository: OrderRepository,
        publisher: EventPublisher,
        logger: Logger | None = None,
    ) -> None:
        self._repository = repository
        self._publisher = publisher
        self._logger = logger or get_logger(__name__)

    async def _load(self, order_id: str) -> Order:
        order = await self._repository.get(OrderId.from_string(order_id))
        if order is None:
            raise OrderNotFoundError(order_id)
        return order

    async def _commit(self, order: Order, log_event: str) -> None:
        events = order.pull_events()
        if not events:
            return  # redelivered event: state already settled
        await self._repository.save(order)
        await self._publisher.publish_all(events)
        self._logger.info(log_event, extra={"order_id": str(order.id)})


class ConfirmOrderCommand(_SettleOrder):
    async def execute(self, order_id: str) -> None:
        order = await self._load(order_id)
        order.confirm()
        await self._commit(order, "order.confirmed")


class RejectOrderCommand(_SettleOrder):
    async def execute(self, order_id: str, reason: str) -> None:
        order = await self._load(order_id)
        order.reject(reason)
        await self._commit(order, "order.rejected")
