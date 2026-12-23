from shopkit.domain.exceptions import ConflictError, EntityNotFoundError


class InsufficientStockError(ConflictError):
    def __init__(self, sku: str, requested: int, available: int) -> None:
        self.sku = sku
        super().__init__(
            f"Insufficient stock for {sku}: requested {requested}, available {available}"
        )


class UnknownSkuError(EntityNotFoundError):
    def __init__(self, sku: str) -> None:
        super().__init__("StockItem", sku)


class ConcurrentUpdateError(Exception):
    """Optimistic-lock conflict on save: reload the aggregate and retry. Not a domain outcome."""
