"""Read use cases: one class per query, each with a single ``execute``."""

from typing import TYPE_CHECKING

from orders.application.dto import OrderOutput
from orders.application.lookup import get_order_or_raise

if TYPE_CHECKING:
    from orders.domain.repositories import OrderRepository


class GetOrderQuery:
    def __init__(self, repository: OrderRepository) -> None:
        self._repository = repository

    async def execute(self, order_id: str) -> OrderOutput:
        return OrderOutput.from_entity(await get_order_or_raise(self._repository, order_id))
