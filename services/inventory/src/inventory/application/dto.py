"""Inputs and outputs of the inventory use cases — the application boundary."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from inventory.domain.entities import StockItem


@dataclass(frozen=True, slots=True)
class StockLineInput:
    sku: str
    quantity: int


@dataclass(frozen=True, slots=True)
class StockOutput:
    sku: str
    available: int
    reserved: int

    @classmethod
    def from_entity(cls, item: StockItem) -> StockOutput:
        return cls(sku=item.sku, available=item.available, reserved=item.reserved)
