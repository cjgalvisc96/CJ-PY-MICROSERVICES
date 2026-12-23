"""Wires the inventory service; with ``main.py``, the only module allowed to import every layer."""

from dependency_injector import containers, providers

from inventory.application.commands import ReleaseStockCommand, ReserveStockCommand
from inventory.application.queries import GetStockQuery
from inventory.config import Settings
from inventory.infrastructure.repositories import DynamoReservationRepository, DynamoStockRepository
from inventory.presentation.event_handlers import build_handlers
from inventory.presentation.grpc_api import InventoryServicer
from shopkit.aws import dynamo_table
from shopkit.container import SharedContainer
from shopkit.messaging.sqs import SqsConsumer


class InventoryContainer(containers.DeclarativeContainer):
    config = providers.Configuration()
    shared = providers.Container(SharedContainer, config=config)

    stock_repository = providers.Singleton(
        DynamoStockRepository,
        table=providers.Singleton(
            dynamo_table,
            config.stock_table,
            region=config.aws_region,
            endpoint_url=config.aws_endpoint_url,
        ),
    )
    reservation_repository = providers.Singleton(
        DynamoReservationRepository,
        table=providers.Singleton(
            dynamo_table,
            config.reservations_table,
            region=config.aws_region,
            endpoint_url=config.aws_endpoint_url,
        ),
    )

    reserve_stock_command = providers.Factory(
        ReserveStockCommand, stock=stock_repository, reservations=reservation_repository
    )
    release_stock_command = providers.Factory(
        ReleaseStockCommand, stock=stock_repository, reservations=reservation_repository
    )
    get_stock_query = providers.Factory(GetStockQuery, stock=stock_repository)

    servicer = providers.Singleton(
        InventoryServicer, reserve_stock=reserve_stock_command, get_stock=get_stock_query
    )
    order_events_consumer = providers.Singleton(
        SqsConsumer,
        shared.sqs_client,
        queue_name=config.consumer_queue,
        handlers=providers.Factory(build_handlers, release_stock=release_stock_command),
        signals=shared.signals,
        concurrency=config.consumer_concurrency,
    )


def build_container(settings: Settings) -> InventoryContainer:
    container = InventoryContainer()
    container.config.from_dict(settings.model_dump())
    return container
