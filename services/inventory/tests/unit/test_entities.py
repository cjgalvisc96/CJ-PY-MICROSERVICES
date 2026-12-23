import pytest

from inventory.domain.entities import Reservation, StockItem
from inventory.domain.exceptions import InsufficientStockError
from shopkit.domain.exceptions import DomainValidationError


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
