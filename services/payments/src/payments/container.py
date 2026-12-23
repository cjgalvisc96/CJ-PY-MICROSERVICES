"""Wires the payments service; with ``main.py``, the only module allowed to import every layer."""

from dependency_injector import containers, providers

from payments.application.commands import ProcessPaymentCommand
from payments.config import Settings
from payments.infrastructure.repositories import DynamoPaymentRepository
from payments.presentation.event_handlers import build_handlers
from shopkit.aws import dynamo_table
from shopkit.container import SharedContainer
from shopkit.messaging.sqs import SqsConsumer


class PaymentsContainer(containers.DeclarativeContainer):
    config = providers.Configuration()
    shared = providers.Container(SharedContainer, config=config)

    payment_repository = providers.Singleton(
        DynamoPaymentRepository,
        table=providers.Singleton(
            dynamo_table,
            config.payments_table,
            region=config.aws_region,
            endpoint_url=config.aws_endpoint_url,
        ),
    )

    process_payment_command = providers.Factory(
        ProcessPaymentCommand,
        repository=payment_repository,
        publisher=shared.event_publisher,
        approval_limit_cents=config.approval_limit_cents,
    )

    order_events_consumer = providers.Singleton(
        SqsConsumer,
        shared.sqs_client,
        queue_name=config.consumer_queue,
        handlers=providers.Factory(build_handlers, process_payment=process_payment_command),
        signals=shared.signals,
        concurrency=config.consumer_concurrency,
    )


def build_container(settings: Settings) -> PaymentsContainer:
    container = PaymentsContainer()
    container.config.from_dict(settings.model_dump())
    return container
