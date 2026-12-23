"""Wires what every service takes from the shared kernel: signals, SQS and the event bus."""

from dependency_injector import containers, providers

from shopkit.aws import aws_client
from shopkit.messaging.eventbridge import EventBridgePublisher
from shopkit.observability.metrics import GoldenSignals


class SharedContainer(containers.DeclarativeContainer):
    config = providers.Configuration()

    signals = providers.Singleton(GoldenSignals)
    sqs_client = providers.Singleton(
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
