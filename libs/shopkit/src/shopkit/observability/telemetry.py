"""OpenTelemetry SDK wiring: traces and metrics over OTLP to the collector.

Logs deliberately stay on stdout (JSON) and are shipped by the collector's filelog receiver, so a
crashing process still leaves its last lines behind.
"""

import logging
from typing import TYPE_CHECKING

from opentelemetry import metrics, trace
from opentelemetry.context import Context
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, Span, SpanProcessor, TracerProvider

from shopkit.context import TRANSACTION_ID_KEY, current_transaction_id

if TYPE_CHECKING:
    from shopkit.config import ServiceSettings

logger = logging.getLogger("shopkit.telemetry")


class TransactionIdSpanProcessor(SpanProcessor):
    """Copies the transaction id from baggage onto every span, so Tempo can search by it."""

    def on_start(self, span: Span, parent_context: Context | None = None) -> None:
        if transaction_id := current_transaction_id(parent_context):
            span.set_attribute(TRANSACTION_ID_KEY, transaction_id)

    def on_end(self, span: ReadableSpan) -> None:
        pass


def build_resource(settings: ServiceSettings) -> Resource:
    return Resource.create(
        {
            "service.name": settings.service_name,
            "service.namespace": "shop",
            "service.version": settings.service_version,
            "deployment.environment.name": settings.environment,
        }
    )


def setup_telemetry(settings: ServiceSettings) -> None:
    """Install global tracer/meter providers. With OTEL_ENABLED=false the API stays no-op,
    except the transaction id, which still propagates because baggage needs no SDK."""
    if not settings.otel_enabled:
        return

    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.botocore import BotocoreInstrumentor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.metrics.view import ExponentialBucketHistogramAggregation, View
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    resource = build_resource(settings)
    endpoint = settings.otel_exporter_otlp_endpoint

    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(TransactionIdSpanProcessor())
    if settings.pyroscope_enabled:
        from pyroscope.otel import PyroscopeSpanProcessor

        # Tags samples with the active span id: Tempo span -> the flame graph of that span.
        tracer_provider.add_span_processor(PyroscopeSpanProcessor())
    tracer_provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, insecure=True))
    )
    trace.set_tracer_provider(tracer_provider)

    reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=endpoint, insecure=True),
        export_interval_millis=settings.otel_metric_export_interval_ms,
    )
    meter_provider = MeterProvider(
        resource=resource,
        metric_readers=[reader],
        # Every histogram is exponential -> a Prometheus native histogram.
        views=[
            View(
                instrument_name="*.duration",
                aggregation=ExponentialBucketHistogramAggregation(max_size=160, max_scale=8),
            )
        ],
    )
    metrics.set_meter_provider(meter_provider)

    BotocoreInstrumentor().instrument()
    logger.info("telemetry.enabled", extra={"otlp_endpoint": endpoint})


def shutdown_telemetry() -> None:
    for provider in (trace.get_tracer_provider(), metrics.get_meter_provider()):
        shutdown = getattr(provider, "shutdown", None)
        if shutdown:
            shutdown()
