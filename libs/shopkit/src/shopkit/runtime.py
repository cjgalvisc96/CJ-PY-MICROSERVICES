"""Process runtime shared by every service: bootstrap observability, run the gRPC server and
the SQS consumers side by side, and shut down gracefully on SIGTERM."""

import asyncio
import contextlib
import logging
import signal
from collections.abc import Callable

import grpc

from shopkit.config import ServiceSettings
from shopkit.messaging.sqs import SqsConsumer
from shopkit.observability.logging import configure_logging
from shopkit.observability.metrics import GoldenSignals
from shopkit.observability.profiling import setup_profiling
from shopkit.observability.telemetry import setup_telemetry, shutdown_telemetry
from shopkit.rpc.server import build_server, enable_reflection, set_serving

logger = logging.getLogger("shopkit.runtime")

# Adds servicers to the server and returns their fully-qualified service names.
RegisterServicers = Callable[[grpc.aio.Server], list[str]]


def bootstrap(settings: ServiceSettings) -> None:
    """Call before building the DI container: instruments are bound to the global providers."""
    configure_logging(
        settings.log_level, service=settings.service_name, environment=settings.environment
    )
    setup_telemetry(settings)
    setup_profiling(settings)


async def serve(
    settings: ServiceSettings,
    signals: GoldenSignals,
    *,
    register: RegisterServicers | None = None,
    consumers: list[SqsConsumer] | None = None,
) -> None:
    consumers = consumers or []
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    # Even a pure worker runs the gRPC server: it hosts the standard health service for probes.
    server, health_servicer = build_server(
        signals,
        port=settings.grpc_port,
        max_concurrent_rpcs=settings.grpc_max_concurrent_rpcs,
    )
    enable_reflection(server, register(server) if register else [])
    await server.start()
    await set_serving(health_servicer, True)

    if consumers:
        signals.observe_queue_depth(lambda: _depths(consumers))
    tasks = [asyncio.create_task(consumer.run()) for consumer in consumers]
    logger.info(
        "service.started",
        extra={"grpc_port": settings.grpc_port, "queues": [c.queue_name for c in consumers]},
    )

    await stop.wait()
    logger.info("service.stopping")
    await set_serving(health_servicer, False)
    for consumer in consumers:
        consumer.stop()
    await server.stop(grace=10)
    with contextlib.suppress(TimeoutError):
        await asyncio.wait_for(asyncio.gather(*tasks, return_exceptions=True), timeout=25)
    shutdown_telemetry()


def _depths(consumers: list[SqsConsumer]) -> dict[str, int]:
    depths: dict[str, int] = {}
    for consumer in consumers:
        with contextlib.suppress(Exception):
            depths[consumer.queue_name] = consumer.depth()
    return depths
