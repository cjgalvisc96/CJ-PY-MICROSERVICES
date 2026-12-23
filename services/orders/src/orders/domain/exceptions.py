from shopkit.domain.exceptions import ConflictError, EntityNotFoundError


class OrderNotFoundError(EntityNotFoundError):
    def __init__(self, order_id: object) -> None:
        super().__init__("Order", order_id)


class OutOfStockError(ConflictError):
    """Inventory could not reserve the requested quantities."""
