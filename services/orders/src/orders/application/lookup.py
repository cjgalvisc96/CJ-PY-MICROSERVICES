from typing import TYPE_CHECKING

from orders.domain.entities import OrderId
from orders.domain.exceptions import OrderNotFoundError

if TYPE_CHECKING:
    from orders.domain.entities import Order
    from orders.domain.repositories import OrderRepository


async def get_order_or_raise(repository: OrderRepository, order_id: str) -> Order:
    """Load an order by its id, or raise the domain's not-found error."""
    order = await repository.get(OrderId(order_id))
    if order is None:
        raise OrderNotFoundError(order_id)
    return order
