import asyncio

import grpc

from orders.config import Settings
from orders.container import OrdersContainer
from orders.presentation.grpc_api import SERVICE_NAME
from shop.orders.v1 import orders_pb2_grpc
from shopkit.runtime import bootstrap, serve


def main() -> None:
    settings = Settings()
    bootstrap(settings)
    container = OrdersContainer()
    container.config.from_dict(settings.model_dump())

    def register(server: grpc.aio.Server) -> list[str]:
        orders_pb2_grpc.add_OrderServiceServicer_to_server(container.servicer(), server)
        return [SERVICE_NAME]

    asyncio.run(
        serve(
            settings,
            container.signals(),
            register=register,
            consumers=[container.payment_events_consumer()],
        )
    )


if __name__ == "__main__":
    main()
