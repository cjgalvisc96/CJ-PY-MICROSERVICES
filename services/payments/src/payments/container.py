"""Wires the payments service; the only module allowed to import across all layers."""

from dependency_injector import containers, providers

from payments.application.process_payment import ProcessPaymentCommand
from payments.infrastructure.dynamo import DynamoPaymentRepository
from payments.presentation.event_handlers import build_handlers
from shopkit.aws import aws_client, dynamo_table
from shopkit.messaging.eventbridge import EventBridgePublisher
from shopkit.messaging.sqs import SqsConsumer
from shopkit.observability.metrics import GoldenSignals


class PaymentsContainer(containers.DeclarativeContainer):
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

    payment_repository = providers.Singleton(
        DynamoPaymentRepository,
        table=providers.Singleton(
            dynamo_table,
            config.payments_table,
            region=config.aws_region,
            endpoint_url=config.aws_endpoint_url,
        ),
    )

    process_payment = providers.Factory(
        ProcessPaymentCommand,
        repository=payment_repository,
        publisher=event_publisher,
        approval_limit_cents=config.approval_limit_cents,
    )

    order_events_consumer = providers.Singleton(
        SqsConsumer,
        sqs,
        queue_name=config.consumer_queue,
        handlers=providers.Factory(build_handlers, process_payment=process_payment),
        signals=signals,
        concurrency=config.consumer_concurrency,
    )
