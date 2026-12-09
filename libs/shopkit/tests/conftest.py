"""Real (in-memory) OpenTelemetry SDK for tests: spans and metrics are asserted, not mocked."""

import pytest
from opentelemetry import trace
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from shopkit.observability.metrics import GoldenSignals
from shopkit.observability.telemetry import TransactionIdSpanProcessor

_exporter = InMemorySpanExporter()
_provider = TracerProvider()
_provider.add_span_processor(TransactionIdSpanProcessor())
_provider.add_span_processor(SimpleSpanProcessor(_exporter))
trace.set_tracer_provider(_provider)  # global, once per process


@pytest.fixture
def spans() -> InMemorySpanExporter:
    _exporter.clear()
    return _exporter


@pytest.fixture
def metric_reader() -> InMemoryMetricReader:
    return InMemoryMetricReader()


@pytest.fixture
def signals(metric_reader: InMemoryMetricReader) -> GoldenSignals:
    provider = MeterProvider(metric_readers=[metric_reader])
    return GoldenSignals(provider.get_meter("test"))


def collect(reader: InMemoryMetricReader) -> dict[str, list]:
    """{metric name: [data points]} from one collection."""
    data = reader.get_metrics_data()
    points: dict[str, list] = {}
    for resource_metrics in data.resource_metrics if data else []:
        for scope in resource_metrics.scope_metrics:
            for metric in scope.metrics:
                points.setdefault(metric.name, []).extend(metric.data.data_points)
    return points


@pytest.fixture
def collect_metrics(metric_reader: InMemoryMetricReader):
    return lambda: collect(metric_reader)
