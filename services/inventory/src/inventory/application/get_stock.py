from inventory.application.dto import StockOutput
from inventory.domain.exceptions import UnknownSkuError
from inventory.domain.repositories import StockRepository


class GetStockQuery:
    def __init__(self, stock: StockRepository) -> None:
        self._stock = stock

    async def execute(self, sku: str) -> StockOutput:
        item = await self._stock.get(sku)
        if item is None:
            raise UnknownSkuError(sku)
        return StockOutput(sku=item.sku, available=item.available, reserved=item.reserved)
