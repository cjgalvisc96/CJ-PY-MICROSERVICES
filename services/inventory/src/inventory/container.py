"""Wires the inventory service; the only module allowed to import across all layers."""

from dependency_injector import containers, providers

from inventory.application.get_stock import GetStockQuery
from inventory.application.release_stock import ReleaseStockCommand
from inventory.application.reserve_stock import ReserveStockCommand
from inventory.infrastructure.dynamo import DynamoReservationRepository, DynamoStockRepository
from inventory.presentation.event_handlers import build_handlers
from inventory.presentation.grpc_api import InventoryServicer
from shopkit.aws import aws_client, dynamo_table
from shopkit.messaging.sqs import SqsConsumer
from shopkit.observability.metrics import GoldenSignals


class InventoryContainer(containers.DeclarativeContainer):
    config = providers.Configuration()

    signals = providers.Singleton(GoldenSignals)
    sqs = providers.Singleton(
        aws_client, "sqs", region=config.aws_region, endpoint_url=config.aws_endpoint_url
    )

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

    reserve_stock = providers.Factory(
        ReserveStockCommand, stock=stock_repository, reservations=reservation_repository
    )
    release_stock = providers.Factory(
        ReleaseStockCommand, stock=stock_repository, reservations=reservation_repository
    )
    get_stock = providers.Factory(GetStockQuery, stock=stock_repository)

    servicer = providers.Singleton(
        InventoryServicer, reserve_stock=reserve_stock, get_stock=get_stock
    )
    order_events_consumer = providers.Singleton(
        SqsConsumer,
        sqs,
        queue_name=config.consumer_queue,
        handlers=providers.Factory(build_handlers, release_stock=release_stock),
        signals=signals,
        concurrency=config.consumer_concurrency,
    )
