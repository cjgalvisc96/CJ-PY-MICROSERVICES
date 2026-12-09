"""The four golden signals — and nothing else.

| Signal     | Instrument |
|------------|------------|
| Traffic    | `_count` of the duration histograms |
| Errors     | the same histograms, split by the bounded `rpc_grpc_status_code` / `outcome` |
| Latency    | `rpc.server.duration`, `rpc.client.duration`, `messaging.process.duration` |
| Saturation | `rpc.server.active_requests` / `...concurrency.limit`, `messaging.queue.depth` |

Histograms are exported as OTLP exponential histograms, which Prometheus stores as **native
histograms**: one series per label set instead of one per bucket, with no bucket layout to tune.

Cardinality is bounded by construction. Attribute values are RPC method names, gRPC status codes,
event types and queue names: all enumerable at build time. Ids of any kind (order, customer,
transaction, trace) are never attributes; they live in traces and logs, and reach a metric only as
an exemplar.
"""

from collections.abc import Callable, Iterable
from typing import Any

from opentelemetry import metrics
from opentelemetry.metrics import CallbackOptions, Observation

METER_NAME = "shopkit"


class GoldenSignals:
    def __init__(self, meter: metrics.Meter | None = None) -> None:
        meter = meter or metrics.get_meter(METER_NAME)
        self._meter = meter
        self.rpc_server_duration = meter.create_histogram(
            "rpc.server.duration", unit="s", description="Duration of inbound RPCs"
        )
        self.rpc_client_duration = meter.create_histogram(
            "rpc.client.duration", unit="s", description="Duration of outbound RPCs"
        )
        self.rpc_server_active = meter.create_up_down_counter(
            "rpc.server.active_requests", description="Inbound RPCs currently in flight"
        )
        self.messaging_process_duration = meter.create_histogram(
            "messaging.process.duration", unit="s", description="Time to handle one consumed event"
        )

    def observe_concurrency_limit(self, limit: int) -> None:
        def callback(_: CallbackOptions) -> Iterable[Observation]:
            yield Observation(limit)

        self._meter.create_observable_gauge(
            "rpc.server.concurrency.limit",
            callbacks=[callback],
            description="Maximum concurrent inbound RPCs the server accepts",
        )

    def observe_queue_depth(self, read_depths: Callable[[], dict[str, int]]) -> None:
        """`read_depths` returns {queue name: visible messages}; called once per export."""

        def callback(_: CallbackOptions) -> Iterable[Observation]:
            for queue, depth in read_depths().items():
                yield Observation(depth, {"messaging.destination.name": queue})

        self._meter.create_observable_gauge(
            "messaging.queue.depth",
            callbacks=[callback],
            description="Messages waiting in a consumed queue (backlog)",
        )


def rpc_attributes(service: str, method: str, status_code: str) -> dict[str, Any]:
    return {"rpc.service": service, "rpc.method": method, "rpc.grpc.status_code": status_code}
