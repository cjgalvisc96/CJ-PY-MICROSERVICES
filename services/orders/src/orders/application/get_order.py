from orders.application.dto import OrderOutput
from orders.domain.exceptions import OrderNotFoundError
from orders.domain.repositories import OrderRepository
from orders.domain.value_objects import OrderId


class GetOrderQuery:
    def __init__(self, repository: OrderRepository) -> None:
        self._repository = repository

    async def execute(self, order_id: str) -> OrderOutput:
        order = await self._repository.get(OrderId.from_string(order_id))
        if order is None:
            raise OrderNotFoundError(order_id)
        return OrderOutput.from_entity(order)
