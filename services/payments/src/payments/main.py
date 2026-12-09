import asyncio

from payments.config import Settings
from payments.container import PaymentsContainer
from shopkit.runtime import bootstrap, serve


def main() -> None:
    settings = Settings()
    bootstrap(settings)
    container = PaymentsContainer()
    container.config.from_dict(settings.model_dump())
    # A pure event worker: no business RPCs, the gRPC server only serves health checks.
    asyncio.run(serve(settings, container.signals(), consumers=[container.order_events_consumer()]))


if __name__ == "__main__":
    main()
