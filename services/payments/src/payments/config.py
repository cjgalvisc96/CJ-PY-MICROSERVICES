from pydantic import computed_field

from shopkit.config import ServiceSettings


class Settings(ServiceSettings):
    service_name: str = "payments"
    event_source: str = "shop.payments"
    approval_limit_cents: int = 500_000

    @computed_field
    @property
    def payments_table(self) -> str:
        return self.resource("payments")

    @computed_field
    @property
    def consumer_queue(self) -> str:
        return self.resource("payments-order-events")
