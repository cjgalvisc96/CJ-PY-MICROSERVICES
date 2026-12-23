import pytest

from inventory.application.commands import ReserveStockCommand
from inventory.application.dto import StockLineInput
from inventory.application.queries import GetStockQuery
from inventory.domain.entities import StockItem
from inventory.domain.exceptions import InsufficientStockError, UnknownSkuError
from shopkit.domain.exceptions import DependencyError

from ..support.fakes import InMemoryReservationRepository, InMemoryStockRepository


def make(*items: StockItem, conflicts: int = 0):
    stock = InMemoryStockRepository(*items, conflicts=conflicts)
    reservations = InMemoryReservationRepository()
    return stock, reservations, ReserveStockCommand(stock, reservations)


async def test_reserve_is_idempotent_per_order():
    stock, _, reserve = make(StockItem("SKU-1", available=5))
    lines = [StockLineInput("SKU-1", 2)]

    assert await reserve.execute("o-1", lines) == "o-1"
    await reserve.execute("o-1", lines)  # client retry

    assert stock.levels("SKU-1") == (3, 2)


async def test_reserve_is_all_or_nothing():
    stock, reservations, reserve = make(
        StockItem("SKU-1", available=5), StockItem("SKU-2", available=0)
    )

    with pytest.raises(InsufficientStockError):
        await reserve.execute("o-1", [StockLineInput("SKU-1", 2), StockLineInput("SKU-2", 1)])

    assert stock.levels("SKU-1") == (5, 0)
    assert reservations.items == {}


async def test_unknown_sku():
    _, _, reserve = make()
    with pytest.raises(UnknownSkuError):
        await reserve.execute("o-1", [StockLineInput("NOPE", 1)])


async def test_optimistic_lock_conflicts_are_retried():
    stock, _, reserve = make(StockItem("SKU-1", available=5), conflicts=2)
    await reserve.execute("o-1", [StockLineInput("SKU-1", 1)])
    assert stock.levels("SKU-1") == (4, 1)


async def test_endless_contention_surfaces_as_dependency_error():
    _, _, reserve = make(StockItem("SKU-1", available=5), conflicts=99)
    with pytest.raises(DependencyError):
        await reserve.execute("o-1", [StockLineInput("SKU-1", 1)])


async def test_get_stock():
    stock, _, _ = make(StockItem("SKU-1", available=5, reserved=1))
    output = await GetStockQuery(stock).execute("SKU-1")
    assert (output.available, output.reserved) == (5, 1)
    with pytest.raises(UnknownSkuError):
        await GetStockQuery(stock).execute("NOPE")
