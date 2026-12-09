from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class StockLineInput:
    sku: str
    quantity: int


@dataclass(frozen=True, slots=True)
class StockOutput:
    sku: str
    available: int
    reserved: int
