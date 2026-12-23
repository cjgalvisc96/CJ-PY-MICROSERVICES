import asyncio

import grpc

from inventory.config import Settings
from inventory.container import build_container
from inventory.presentation.grpc_api import SERVICE_NAME
from shop.inventory.v1 import inventory_pb2_grpc
from shopkit.runtime import bootstrap, serve


def main() -> None:
    settings = Settings()
    bootstrap(settings)
    container = build_container(settings)

    def register(server: grpc.aio.Server) -> list[str]:
        inventory_pb2_grpc.add_InventoryServiceServicer_to_server(container.servicer(), server)
        return [SERVICE_NAME]

    asyncio.run(
        serve(
            settings,
            container.shared.signals(),
            register=register,
            consumers=[container.order_events_consumer()],
        )
    )


if __name__ == "__main__":
    main()
