import json
import logging

from opentelemetry import context as otel_context
from opentelemetry import trace

from shopkit.config import ServiceSettings
from shopkit.context import with_transaction_id
from shopkit.observability.logging import JsonFormatter, configure_logging, get_logger


def _record(**extra) -> logging.LogRecord:
    record = logging.LogRecord("orders", logging.INFO, __file__, 1, "order.placed", None, None)
    record.__dict__.update(extra)
    return record


def test_log_line_is_json_with_trace_and_transaction_correlation():
    formatter = JsonFormatter("orders", "dev")
    token = otel_context.attach(with_transaction_id("tx-7"))
    try:
        with trace.get_tracer("test").start_as_current_span("op") as span:
            line = json.loads(formatter.format(_record(order_id="o-1")))
    finally:
        otel_context.detach(token)

    assert line["message"] == "order.placed"
    assert (line["service"], line["env"], line["order_id"]) == ("orders", "dev", "o-1")
    assert line["transaction_id"] == "tx-7"
    assert line["trace_id"] == format(span.get_span_context().trace_id, "032x")


def test_log_line_outside_a_span_has_no_trace_fields():
    line = json.loads(JsonFormatter().format(_record()))
    assert "trace_id" not in line and "transaction_id" not in line


def test_exceptions_are_serialized():
    try:
        raise ValueError("boom")
    except ValueError:
        import sys

        record = logging.LogRecord("x", logging.ERROR, __file__, 1, "failed", None, sys.exc_info())
    assert "ValueError: boom" in json.loads(JsonFormatter().format(record))["exc_info"]


def test_configure_logging_installs_json_handler():
    configure_logging("warning", service="svc", environment="test")
    root = logging.getLogger()
    assert root.level == logging.WARNING
    assert isinstance(root.handlers[0].formatter, JsonFormatter)
    assert get_logger("a") is logging.getLogger("a")


def test_settings_derive_resource_names_from_the_prefix():
    settings = ServiceSettings(resource_prefix="shop-dev")
    assert settings.event_bus_name == "shop-dev"
    assert settings.resource("orders") == "shop-dev-orders"
    assert settings.model_dump()["event_bus_name"] == "shop-dev"
