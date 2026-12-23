"""Wires the orders service; with ``main.py``, the only module allowed to import every layer."""

from dependency_injector import containers, providers

from orders.application.commands import ConfirmOrderCommand, PlaceOrderCommand, RejectOrderCommand
from orders.application.queries import GetOrderQuery
from orders.config import Settings
from orders.infrastructure.gateways import GrpcInventoryGateway
from orders.infrastructure.repositories import DynamoOrderRepository
from orders.presentation.event_handlers import build_handlers
from orders.presentation.grpc_api import OrderServicer
from shopkit.aws import dynamo_table
from shopkit.container import SharedContainer
from shopkit.messaging.sqs import SqsConsumer
from shopkit.rpc.client import insecure_channel


class OrdersContainer(containers.DeclarativeContainer):
    config = providers.Configuration()
    shared = providers.Container(SharedContainer, config=config)

    order_repository = providers.Singleton(
        DynamoOrderRepository,
        table=providers.Singleton(
            dynamo_table,
            config.orders_table,
            region=config.aws_region,
            endpoint_url=config.aws_endpoint_url,
        ),
    )
    inventory_gateway = providers.Singleton(
        GrpcInventoryGateway,
        providers.Singleton(insecure_channel, config.inventory_target, shared.signals),
        timeout_seconds=config.inventory_timeout_seconds,
    )

    place_order_command = providers.Factory(
        PlaceOrderCommand,
        repository=order_repository,
        inventory=inventory_gateway,
        publisher=shared.event_publisher,
    )
    confirm_order_command = providers.Factory(
        ConfirmOrderCommand, repository=order_repository, publisher=shared.event_publisher
    )
    reject_order_command = providers.Factory(
        RejectOrderCommand, repository=order_repository, publisher=shared.event_publisher
    )
    get_order_query = providers.Factory(GetOrderQuery, repository=order_repository)

    servicer = providers.Singleton(
        OrderServicer, place_order=place_order_command, get_order=get_order_query
    )
    payment_events_consumer = providers.Singleton(
        SqsConsumer,
        shared.sqs_client,
        queue_name=config.consumer_queue,
        handlers=providers.Factory(
            build_handlers,
            confirm_order=confirm_order_command,
            reject_order=reject_order_command,
        ),
        signals=shared.signals,
        concurrency=config.consumer_concurrency,
    )


def build_container(settings: Settings) -> OrdersContainer:
    container = OrdersContainer()
    container.config.from_dict(settings.model_dump())
    return container
