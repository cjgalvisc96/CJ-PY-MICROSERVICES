from pydantic import computed_field

from shopkit.config import ServiceSettings


class Settings(ServiceSettings):
    service_name: str = "orders"
    event_source: str = "shop.orders"
    # `dns:///` + a headless Service gives client-side load balancing across inventory pods.
    inventory_target: str = "dns:///localhost:50052"
    inventory_timeout_seconds: float = 2.0

    @computed_field
    @property
    def orders_table(self) -> str:
        return self.resource("orders")

    @computed_field
    @property
    def consumer_queue(self) -> str:
        return self.resource("orders-payment-events")
