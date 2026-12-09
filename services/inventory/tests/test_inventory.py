import pytest

from inventory.application.dto import StockLineInput
from inventory.application.get_stock import GetStockQuery
from inventory.application.release_stock import ReleaseStockCommand
from inventory.application.reserve_stock import ReserveStockCommand
from inventory.domain.exceptions import InsufficientStockError, UnknownSkuError
from inventory.domain.reservation import Reservation
from inventory.domain.stock_item import StockItem
from inventory.presentation.event_handlers import build_handlers
from shopkit.domain import DependencyError, DomainValidationError

from .fakes import InMemoryReservationRepository, InMemoryStockRepository


def make(*items: StockItem, conflicts: int = 0):
    stock = InMemoryStockRepository(*items, conflicts=conflicts)
    reservations = InMemoryReservationRepository()
    return (
        stock,
        reservations,
        ReserveStockCommand(stock, reservations),
        ReleaseStockCommand(stock, reservations),
    )


class TestStockItem:
    def test_reserve_moves_units_from_available_to_reserved(self):
        item = StockItem("SKU-1", available=5)
        item.reserve(2)
        assert (item.available, item.reserved) == (3, 2)

    def test_cannot_reserve_more_than_available(self):
        with pytest.raises(InsufficientStockError):
            StockItem("SKU-1", available=1).reserve(2)

    @pytest.mark.parametrize("quantity", [0, -1])
    def test_quantity_must_be_positive(self, quantity):
        with pytest.raises(DomainValidationError):
            StockItem("SKU-1", available=1).reserve(quantity)

    def test_release_never_exceeds_what_was_reserved(self):
        item = StockItem("SKU-1", available=0, reserved=2)
        item.release(5)
        assert (item.available, item.reserved) == (2, 0)

    def test_invariants(self):
        with pytest.raises(DomainValidationError):
            StockItem(" ", available=1)
        with pytest.raises(DomainValidationError):
            StockItem("SKU-1", available=-1)
        with pytest.raises(DomainValidationError):
            Reservation(order_id="", lines=())
        with pytest.raises(DomainValidationError):
            Reservation(order_id="o-1", lines=())


async def test_reserve_is_idempotent_per_order():
    stock, _, reserve, _ = make(StockItem("SKU-1", available=5))
    lines = [StockLineInput("SKU-1", 2)]

    assert await reserve.execute("o-1", lines) == "o-1"
    await reserve.execute("o-1", lines)  # client retry

    assert stock.levels("SKU-1") == (3, 2)


async def test_reserve_is_all_or_nothing():
    stock, reservations, reserve, _ = make(
        StockItem("SKU-1", available=5), StockItem("SKU-2", available=0)
    )

    with pytest.raises(InsufficientStockError):
        await reserve.execute("o-1", [StockLineInput("SKU-1", 2), StockLineInput("SKU-2", 1)])

    assert stock.levels("SKU-1") == (5, 0)
    assert reservations.items == {}


async def test_unknown_sku():
    _, _, reserve, _ = make()
    with pytest.raises(UnknownSkuError):
        await reserve.execute("o-1", [StockLineInput("NOPE", 1)])


async def test_optimistic_lock_conflicts_are_retried():
    stock, _, reserve, _ = make(StockItem("SKU-1", available=5), conflicts=2)
    await reserve.execute("o-1", [StockLineInput("SKU-1", 1)])
    assert stock.levels("SKU-1") == (4, 1)


async def test_endless_contention_surfaces_as_dependency_error():
    _, _, reserve, _ = make(StockItem("SKU-1", available=5), conflicts=99)
    with pytest.raises(DependencyError):
        await reserve.execute("o-1", [StockLineInput("SKU-1", 1)])


async def test_order_rejected_event_releases_stock_once():
    stock, reservations, reserve, release = make(StockItem("SKU-1", available=5))
    await reserve.execute("o-1", [StockLineInput("SKU-1", 2)])
    handlers = build_handlers(release)

    await handlers["OrderRejected"]({"order_id": "o-1", "reason": "declined"})
    await handlers["OrderRejected"]({"order_id": "o-1", "reason": "declined"})  # redelivery
    await handlers["OrderRejected"]({"order_id": "never-reserved"})

    assert stock.levels("SKU-1") == (5, 0)
    assert not reservations.items["o-1"].is_active


async def test_get_stock():
    stock, _, _, _ = make(StockItem("SKU-1", available=5, reserved=1))
    output = await GetStockQuery(stock).execute("SKU-1")
    assert (output.available, output.reserved) == (5, 1)
    with pytest.raises(UnknownSkuError):
        await GetStockQuery(stock).execute("NOPE")
