"""Wires the orders service; the only module allowed to import across all layers."""

from dependency_injector import containers, providers

from orders.application.get_order import GetOrderQuery
from orders.application.place_order import PlaceOrderCommand
from orders.application.settle_order import ConfirmOrderCommand, RejectOrderCommand
from orders.infrastructure.dynamo import DynamoOrderRepository
from orders.infrastructure.inventory_grpc import GrpcInventoryGateway
from orders.presentation.event_handlers import build_handlers
from orders.presentation.grpc_api import OrderServicer
from shopkit.aws import aws_client, dynamo_table
from shopkit.messaging.eventbridge import EventBridgePublisher
from shopkit.messaging.sqs import SqsConsumer
from shopkit.observability.metrics import GoldenSignals
from shopkit.rpc.client import insecure_channel


class OrdersContainer(containers.DeclarativeContainer):
    config = providers.Configuration()

    signals = providers.Singleton(GoldenSignals)
    sqs = providers.Singleton(
        aws_client, "sqs", region=config.aws_region, endpoint_url=config.aws_endpoint_url
    )
    event_publisher = providers.Singleton(
        EventBridgePublisher,
        providers.Singleton(
            aws_client, "events", region=config.aws_region, endpoint_url=config.aws_endpoint_url
        ),
        bus_name=config.event_bus_name,
        source=config.event_source,
    )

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
        providers.Singleton(insecure_channel, config.inventory_target, signals),
        timeout_seconds=config.inventory_timeout_seconds,
    )

    place_order = providers.Factory(
        PlaceOrderCommand,
        repository=order_repository,
        inventory=inventory_gateway,
        publisher=event_publisher,
    )
    confirm_order = providers.Factory(
        ConfirmOrderCommand, repository=order_repository, publisher=event_publisher
    )
    reject_order = providers.Factory(
        RejectOrderCommand, repository=order_repository, publisher=event_publisher
    )
    get_order = providers.Factory(GetOrderQuery, repository=order_repository)

    servicer = providers.Singleton(OrderServicer, place_order=place_order, get_order=get_order)
    payment_events_consumer = providers.Singleton(
        SqsConsumer,
        sqs,
        queue_name=config.consumer_queue,
        handlers=providers.Factory(
            build_handlers, confirm_order=confirm_order, reject_order=reject_order
        ),
        signals=signals,
        concurrency=config.consumer_concurrency,
    )
