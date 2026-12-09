from inventory.domain.exceptions import ConcurrentUpdateError
from inventory.domain.reservation import Reservation
from inventory.domain.stock_item import StockItem


class InMemoryStockRepository:
    def __init__(self, *items: StockItem, conflicts: int = 0) -> None:
        self._items = {item.sku: (item.available, item.reserved, item.version) for item in items}
        self._conflicts = conflicts  # number of saves that lose the optimistic-lock race

    async def get(self, sku: str) -> StockItem | None:
        if sku not in self._items:
            return None
        available, reserved, version = self._items[sku]
        return StockItem(sku=sku, available=available, reserved=reserved, version=version)

    async def save(self, item: StockItem) -> None:
        if self._conflicts:
            self._conflicts -= 1
            raise ConcurrentUpdateError(item.sku)
        self._items[item.sku] = (item.available, item.reserved, item.version + 1)

    def levels(self, sku: str) -> tuple[int, int]:
        return self._items[sku][:2]


class InMemoryReservationRepository:
    def __init__(self) -> None:
        self.items: dict[str, Reservation] = {}

    async def get(self, order_id: str) -> Reservation | None:
        return self.items.get(order_id)

    async def save(self, reservation: Reservation) -> None:
        self.items[reservation.order_id] = reservation
