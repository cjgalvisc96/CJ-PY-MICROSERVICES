import asyncio

from payments.config import Settings
from payments.container import build_container
from shopkit.runtime import bootstrap, serve


def main() -> None:
    settings = Settings()
    bootstrap(settings)
    container = build_container(settings)
    # A pure event worker: no business RPCs, the gRPC server only serves health checks.
    asyncio.run(
        serve(settings, container.shared.signals(), consumers=[container.order_events_consumer()])
    )


if __name__ == "__main__":
    main()
