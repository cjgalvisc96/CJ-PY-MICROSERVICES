"""gRPC client plumbing: propagates trace context + transaction id and records client-side
golden signals for the dependency."""

import time
from typing import Any

import grpc
from opentelemetry import propagate, trace
from opentelemetry.trace import SpanKind, StatusCode

from shopkit.context import TRANSACTION_ID_HEADER, current_transaction_id
from shopkit.observability.metrics import GoldenSignals, rpc_attributes
from shopkit.rpc.errors import SERVER_FAULT_CODES
from shopkit.rpc.server import split_method

tracer = trace.get_tracer("shopkit.rpc")


class ObservabilityClientInterceptor(grpc.aio.UnaryUnaryClientInterceptor):
    def __init__(self, signals: GoldenSignals | None = None) -> None:
        self._signals = signals

    async def intercept_unary_unary(
        self, continuation: Any, client_call_details: grpc.aio.ClientCallDetails, request: Any
    ) -> Any:
        raw_method = client_call_details.method
        full_method = raw_method.decode() if isinstance(raw_method, bytes) else str(raw_method)
        service, method = split_method(full_method)
        started = time.perf_counter()
        with tracer.start_as_current_span(
            f"{service}/{method}",
            kind=SpanKind.CLIENT,
            attributes={"rpc.system": "grpc", "rpc.service": service, "rpc.method": method},
        ) as span:
            carrier: dict[str, str] = {}
            propagate.inject(carrier)
            if transaction_id := current_transaction_id():
                carrier[TRANSACTION_ID_HEADER] = transaction_id
            metadata = grpc.aio.Metadata(*(client_call_details.metadata or ()))
            for key, value in carrier.items():
                metadata.add(key, value)
            call = await continuation(
                grpc.aio.ClientCallDetails(
                    method=client_call_details.method,
                    timeout=client_call_details.timeout,
                    metadata=metadata,
                    credentials=client_call_details.credentials,
                    wait_for_ready=client_call_details.wait_for_ready,
                ),
                request,
            )
            status: grpc.StatusCode = await call.code()
            span.set_attribute("rpc.grpc.status_code", status.value[0])
            if status in SERVER_FAULT_CODES:
                span.set_status(StatusCode.ERROR, status.name)
            if self._signals:
                self._signals.rpc_client_duration.record(
                    time.perf_counter() - started, rpc_attributes(service, method, status.name)
                )
            return call


def insecure_channel(target: str, signals: GoldenSignals | None = None) -> grpc.aio.Channel:
    """Plaintext channel for in-mesh calls, with client-side round-robin over pod IPs
    (use a headless Service / `dns:///` target so new replicas are picked up)."""
    return grpc.aio.insecure_channel(
        target,
        interceptors=[ObservabilityClientInterceptor(signals)],
        options=[("grpc.service_config", '{"loadBalancingConfig": [{"round_robin": {}}]}')],
    )
