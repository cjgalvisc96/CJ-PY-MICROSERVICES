from logging import Logger

from inventory.application.stock_updates import update_stock
from inventory.domain.repositories import ReservationRepository, StockRepository
from shopkit.observability.logging import get_logger


class ReleaseStockCommand:
    """Compensation step of the order saga: a rejected order gives its stock back."""

    def __init__(
        self,
        stock: StockRepository,
        reservations: ReservationRepository,
        logger: Logger | None = None,
    ) -> None:
        self._stock = stock
        self._reservations = reservations
        self._logger = logger or get_logger(__name__)

    async def execute(self, order_id: str) -> None:
        reservation = await self._reservations.get(order_id)
        if reservation is None or not reservation.is_active:
            return  # nothing held, or a redelivered event
        for line in reservation.lines:
            await update_stock(self._stock, line.sku, lambda item, q=line.quantity: item.release(q))
        reservation.release()
        await self._reservations.save(reservation)
        self._logger.info("stock.released", extra={"order_id": order_id})
