"""Load-mutate-save with optimistic-lock retry, shared by the stock use cases."""

from collections.abc import Callable

from inventory.domain.entities import StockItem
from inventory.domain.exceptions import ConcurrentUpdateError, UnknownSkuError
from inventory.domain.repositories import StockRepository
from shopkit.domain.exceptions import DependencyError

_MAX_ATTEMPTS = 5


async def update_stock(
    repository: StockRepository, sku: str, mutate: Callable[[StockItem], None]
) -> None:
    for _ in range(_MAX_ATTEMPTS):
        item = await repository.get(sku)
        if item is None:
            raise UnknownSkuError(sku)
        mutate(item)
        try:
            await repository.save(item)
        except ConcurrentUpdateError:
            continue
        return
    raise DependencyError(f"Stock for {sku} is too contended, retry later")
