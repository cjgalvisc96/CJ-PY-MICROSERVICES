"""Transaction id: one business-level correlation id for a whole journey.

It enters at the edge (`x-transaction-id` gRPC metadata, or is generated there), travels in
OpenTelemetry baggage across gRPC hops and inside the event envelope across EventBridge, and is
stamped on every span and log line. It is never a metric label: unbounded cardinality.
"""

from uuid import uuid4

from opentelemetry import baggage, context
from opentelemetry.context import Context

TRANSACTION_ID_HEADER = "x-transaction-id"
TRANSACTION_ID_KEY = "transaction.id"


def new_transaction_id() -> str:
    return uuid4().hex


def current_transaction_id(ctx: Context | None = None) -> str | None:
    value = baggage.get_baggage(TRANSACTION_ID_KEY, ctx)
    return str(value) if value else None


def with_transaction_id(transaction_id: str, ctx: Context | None = None) -> Context:
    return baggage.set_baggage(TRANSACTION_ID_KEY, transaction_id, ctx or context.get_current())
