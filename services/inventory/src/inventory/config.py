from pydantic import computed_field

from shopkit.config import ServiceSettings


class Settings(ServiceSettings):
    service_name: str = "inventory"
    event_source: str = "shop.inventory"

    @computed_field
    @property
    def stock_table(self) -> str:
        return self.resource("inventory-stock")

    @computed_field
    @property
    def reservations_table(self) -> str:
        return self.resource("inventory-reservations")

    @computed_field
    @property
    def consumer_queue(self) -> str:
        return self.resource("inventory-order-events")
