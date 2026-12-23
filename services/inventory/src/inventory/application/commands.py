"""Write use cases: one class per command, each with a single ``execute``."""

from typing import TYPE_CHECKING

from inventory.application.stock_updates import update_stock
from inventory.domain.entities import Reservation, ReservationLine
from shopkit.domain.exceptions import DomainError
from shopkit.observability.logging import get_logger

if TYPE_CHECKING:
    from inventory.application.dto import StockLineInput
    from inventory.domain.repositories import ReservationRepository, StockRepository

logger = get_logger(__name__)


class ReserveStockCommand:
    """Reserve every line of an order, or nothing."""

    def __init__(
        self,
        stock: StockRepository,
        reservations: ReservationRepository,
    ) -> None:
        self._stock = stock
        self._reservations = reservations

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
        logger.info("stock.reserved", extra={"order_id": order_id, "lines": len(lines)})
        return order_id


class ReleaseStockCommand:
    """Compensation step of the order saga: a rejected order gives its stock back."""

    def __init__(
        self,
        stock: StockRepository,
        reservations: ReservationRepository,
    ) -> None:
        self._stock = stock
        self._reservations = reservations

    async def execute(self, order_id: str) -> None:
        reservation = await self._reservations.get(order_id)
        if reservation is None or not reservation.is_active:
            return  # nothing held, or a redelivered event
        for line in reservation.lines:
            await update_stock(self._stock, line.sku, lambda item, q=line.quantity: item.release(q))
        reservation.release()
        await self._reservations.save(reservation)
        logger.info("stock.released", extra={"order_id": order_id})
