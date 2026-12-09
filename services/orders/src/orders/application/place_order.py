from logging import Logger

from orders.application.dto import OrderOutput, PlaceOrderInput
from orders.application.ports import InventoryGateway
from orders.domain.order import Order
from orders.domain.repositories import OrderRepository
from orders.domain.value_objects import Money, OrderLine
from shopkit.domain import EventPublisher
from shopkit.observability.logging import get_logger


class PlaceOrderCommand:
    """Validate -> reserve stock (sync) -> persist PENDING -> announce OrderPlaced (async)."""

    def __init__(
        self,
        repository: OrderRepository,
        inventory: InventoryGateway,
        publisher: EventPublisher,
        logger: Logger | None = None,
    ) -> None:
        self._repository = repository
        self._inventory = inventory
        self._publisher = publisher
        self._logger = logger or get_logger(__name__)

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
        self._logger.info(
            "order.placed", extra={"order_id": str(order.id), "total_cents": order.total.cents}
        )
        return OrderOutput.from_entity(order)
