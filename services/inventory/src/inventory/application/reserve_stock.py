from logging import Logger

from inventory.application.dto import StockLineInput
from inventory.application.stock_updates import update_stock
from inventory.domain.repositories import ReservationRepository, StockRepository
from inventory.domain.reservation import Reservation, ReservationLine
from shopkit.domain import DomainError
from shopkit.observability.logging import get_logger


class ReserveStockCommand:
    """Reserve every line of an order, or nothing."""

    def __init__(
        self,
        stock: StockRepository,
        reservations: ReservationRepository,
        logger: Logger | None = None,
    ) -> None:
        self._stock = stock
        self._reservations = reservations
        self._logger = logger or get_logger(__name__)

    async def execute(self, order_id: str, lines: list[StockLineInput]) -> str:
        if await self._reservations.get(order_id) is not None:
            return order_id  # retried call: already reserved
        reservation = Reservation(
            order_id=order_id,
            lines=tuple(ReservationLine(line.sku, line.quantity) for line in lines),
        )
        done: list[ReservationLine] = []
        try:
            for line in reservation.lines:
                await update_stock(
                    self._stock, line.sku, lambda item, q=line.quantity: item.reserve(q)
                )
                done.append(line)
        except DomainError:
            for line in done:  # all-or-nothing: give back what we already took
                await update_stock(
                    self._stock, line.sku, lambda item, q=line.quantity: item.release(q)
                )
            raise
        await self._reservations.save(reservation)
        self._logger.info("stock.reserved", extra={"order_id": order_id, "lines": len(lines)})
        return order_id
