"""What orders needs from other services, expressed in its own terms."""

from typing import Protocol

from orders.domain.value_objects import OrderId, OrderLine


class InventoryGateway(Protocol):
    async def reserve(self, order_id: OrderId, lines: tuple[OrderLine, ...]) -> None:
        """Reserve stock for every line, all-or-nothing.

        Raises OutOfStockError when stock is short, DomainValidationError for an unknown SKU and
        DependencyError when inventory cannot be reached.
        """
        ...
