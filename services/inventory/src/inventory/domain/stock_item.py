"""StockItem aggregate: how many units of a SKU can still be promised to orders."""

from dataclasses import dataclass

from inventory.domain.exceptions import InsufficientStockError
from shopkit.domain import AggregateRoot, DomainValidationError


@dataclass(eq=False)
class StockItem(AggregateRoot):
    sku: str
    available: int
    reserved: int = 0
    version: int = 0  # optimistic-lock token, bumped by the repository on save

    def __post_init__(self) -> None:
        super().__init__()
        if not self.sku.strip():
            raise DomainValidationError("SKU must not be empty")
        if self.available < 0 or self.reserved < 0:
            raise DomainValidationError("Stock quantities must not be negative")

    def reserve(self, quantity: int) -> None:
        if quantity <= 0:
            raise DomainValidationError("Reserved quantity must be positive")
        if quantity > self.available:
            raise InsufficientStockError(self.sku, quantity, self.available)
        self.available -= quantity
        self.reserved += quantity

    def release(self, quantity: int) -> None:
        """Return previously reserved units to the sellable pool."""
        quantity = min(quantity, self.reserved)
        self.reserved -= quantity
        self.available += quantity
