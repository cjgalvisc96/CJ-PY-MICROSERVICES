import asyncio
import os
import signal

import grpc

from shopkit.config import ServiceSettings
from shopkit.domain.exceptions import DomainError
from shopkit.messaging.sqs import SqsConsumer
from shopkit.rpc.errors import status_for
from shopkit.runtime import bootstrap, serve

from ..support.fakes import FakeSqs


class FlakySqs(FakeSqs):
    """First receive fails (as a network blip would), later ones return nothing."""

    def __init__(self) -> None:
        super().__init__()
        self.receives = 0

    def receive_message(self, **kwargs):
        self.receives += 1
        if self.receives == 1:
            raise ConnectionError("blip")
        return super().receive_message(**kwargs)


async def test_serve_runs_until_sigterm_and_reports_queue_depth(
    signals, collect_metrics, monkeypatch
):
    # The real shutdown would close the process-wide tracer provider other tests share.
    flushed: list[bool] = []
    monkeypatch.setattr("shopkit.runtime.shutdown_telemetry", lambda: flushed.append(True))
    settings = ServiceSettings(service_name="svc", grpc_port=0, environment="test")
    bootstrap(settings)  # telemetry disabled: only logging is configured
    sqs = FlakySqs()
    consumer = SqsConsumer(
        sqs, queue_name="q", handlers={}, signals=signals, wait_seconds=0, retry_delay_seconds=0
    )
    registered: list[grpc.aio.Server] = []

    def register(server: grpc.aio.Server) -> list[str]:
        registered.append(server)
        return []

    task = asyncio.create_task(serve(settings, signals, register=register, consumers=[consumer]))
    while sqs.receives < 2:  # survived the failed receive and kept polling
        await asyncio.sleep(0.01)
    depth = collect_metrics()["messaging.queue.depth"][0]
    os.kill(os.getpid(), signal.SIGTERM)
    await asyncio.wait_for(task, timeout=15)

    assert registered
    assert flushed == [True]  # telemetry is flushed on the way out
    assert (depth.value, dict(depth.attributes)) == (0, {"messaging.destination.name": "q"})


def test_unmapped_domain_error_is_unknown():
    assert status_for(DomainError("?")) is grpc.StatusCode.UNKNOWN
