"""gRPC server plumbing: one interceptor gives every RPC a span, a transaction id, golden-signal
metrics, a correlated access log and domain-error translation."""

import logging
import time
from collections.abc import Awaitable, Callable
from typing import Any

import grpc
from grpc_health.v1 import health, health_pb2, health_pb2_grpc
from grpc_reflection.v1alpha import reflection
from opentelemetry import context as otel_context
from opentelemetry import propagate, trace
from opentelemetry.trace import SpanKind, StatusCode

from shopkit.context import (
    TRANSACTION_ID_HEADER,
    current_transaction_id,
    new_transaction_id,
    with_transaction_id,
)
from shopkit.domain.exceptions import DomainError
from shopkit.observability.metrics import GoldenSignals, rpc_attributes
from shopkit.rpc.errors import SERVER_FAULT_CODES, status_for

logger = logging.getLogger("shopkit.rpc.server")
tracer = trace.get_tracer("shopkit.rpc")

# grpc_health exposes the asyncio servicer dynamically, which type checkers cannot see.
HealthServicer: Any = health.aio.HealthServicer  # pyright: ignore[reportAttributeAccessIssue]

_INFRA_PREFIXES = ("/grpc.health.", "/grpc.reflection.")


def split_method(full_method: str) -> tuple[str, str]:
    """'/shop.orders.v1.OrderService/PlaceOrder' -> (service, method)."""
    service, _, method = full_method.lstrip("/").partition("/")
    return service, method


class ObservabilityInterceptor(grpc.aio.ServerInterceptor):
    def __init__(self, signals: GoldenSignals) -> None:
        self._signals = signals

    async def intercept_service(self, continuation: Any, handler_call_details: Any) -> Any:
        handler = await continuation(handler_call_details)
        full_method: str = handler_call_details.method
        if (
            handler is None
            or handler.unary_unary is None
            or full_method.startswith(_INFRA_PREFIXES)
        ):
            return handler
        metadata = {k: str(v) for k, v in handler_call_details.invocation_metadata}
        return grpc.unary_unary_rpc_method_handler(
            self._wrap(handler.unary_unary, full_method, metadata),
            request_deserializer=handler.request_deserializer,
            response_serializer=handler.response_serializer,
        )

    def _wrap(
        self,
        inner: Callable[[Any, Any], Awaitable[Any]],
        full_method: str,
        metadata: dict[str, str],
    ) -> Callable[[Any, grpc.aio.ServicerContext], Awaitable[Any]]:
        service, method = split_method(full_method)

        async def behavior(request: Any, context: grpc.aio.ServicerContext) -> Any:
            ctx = propagate.extract(metadata)
            transaction_id = (
                metadata.get(TRANSACTION_ID_HEADER)
                or current_transaction_id(ctx)
                or new_transaction_id()
            )
            token = otel_context.attach(with_transaction_id(transaction_id, ctx))
            status = grpc.StatusCode.OK
            started = time.perf_counter()
            self._signals.rpc_server_active.add(1, {"rpc.service": service})
            try:
                with tracer.start_as_current_span(
                    f"{service}/{method}",
                    kind=SpanKind.SERVER,
                    attributes={"rpc.system": "grpc", "rpc.service": service, "rpc.method": method},
                    # abort() raises by design; only server faults mark the span as an error.
                    record_exception=False,
                    set_status_on_exception=False,
                ) as span:
                    try:
                        await context.send_initial_metadata(
                            ((TRANSACTION_ID_HEADER, transaction_id),)
                        )
                        return await inner(request, context)
                    except DomainError as exc:
                        status = status_for(exc)
                        await context.abort(status, str(exc))
                    except grpc.aio.AbortError:
                        status = context.code() or grpc.StatusCode.UNKNOWN
                        raise
                    except Exception:
                        status = grpc.StatusCode.INTERNAL
                        logger.exception("rpc.unhandled", extra={"rpc_method": method})
                        await context.abort(status, "internal error")
                    finally:
                        elapsed = time.perf_counter() - started
                        span.set_attribute("rpc.grpc.status_code", status.value[0])
                        if status in SERVER_FAULT_CODES:
                            span.set_status(StatusCode.ERROR, status.name)
                        self._signals.rpc_server_duration.record(
                            elapsed, rpc_attributes(service, method, status.name)
                        )
                        logger.info(
                            "rpc.handled",
                            extra={
                                "rpc_service": service,
                                "rpc_method": method,
                                "grpc_status": status.name,
                                "duration_ms": round(elapsed * 1000, 2),
                            },
                        )
            finally:
                self._signals.rpc_server_active.add(-1, {"rpc.service": service})
                otel_context.detach(token)

        return behavior


def build_server(
    signals: GoldenSignals, *, port: int, max_concurrent_rpcs: int
) -> tuple[grpc.aio.Server, Any]:
    """A server with the observability interceptor and standard health checking.
    Callers add their servicers, then `enable_reflection` and `await server.start()`."""
    server = grpc.aio.server(
        interceptors=[ObservabilityInterceptor(signals)],
        maximum_concurrent_rpcs=max_concurrent_rpcs,
    )
    signals.observe_concurrency_limit(max_concurrent_rpcs)
    health_servicer = HealthServicer()
    health_pb2_grpc.add_HealthServicer_to_server(health_servicer, server)
    server.add_insecure_port(f"[::]:{port}")
    return server, health_servicer


def enable_reflection(server: grpc.aio.Server, service_names: list[str]) -> None:
    """Lets grpcurl / the CUJ tooling discover the API without the .proto files."""
    reflection.enable_server_reflection(
        [*service_names, health.SERVICE_NAME, reflection.SERVICE_NAME], server
    )


async def set_serving(health_servicer: Any, serving: bool) -> None:
    status = (
        health_pb2.HealthCheckResponse.SERVING
        if serving
        else health_pb2.HealthCheckResponse.NOT_SERVING
    )
    await health_servicer.set("", status)
