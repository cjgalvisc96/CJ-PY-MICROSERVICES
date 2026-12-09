"""Synthetic prober: runs the CUJs on a loop from inside the cluster.

It is a black-box client, so its metrics are the closest thing to "what the customer sees":
`cuj.duration` by `journey` and `outcome` drives the CUJ SLO and its burn-rate alerts.
"""

import asyncio
import contextlib
import logging
import signal
import time

from opentelemetry import metrics, trace
from pydantic_settings import SettingsConfigDict

from cuj.journeys import JOURNEYS, JourneyError
from shopkit.config import ServiceSettings
from shopkit.observability.metrics import GoldenSignals
from shopkit.rpc.client import insecure_channel
from shopkit.runtime import bootstrap

logger = logging.getLogger("cuj.prober")


class ProberSettings(ServiceSettings):
    model_config = SettingsConfigDict(extra="ignore")

    service_name: str = "cuj-prober"
    orders_target: str = "dns:///localhost:50051"
    interval_seconds: float = 5.0
    settle_timeout_seconds: float = 15.0
    sku: str = "SKU-COFFEE"


async def run(settings: ProberSettings) -> None:
    duration = metrics.get_meter("cuj").create_histogram(
        "cuj.duration", unit="s", description="End-to-end duration of one critical user journey"
    )
    tracer = trace.get_tracer("cuj")
    channel = insecure_channel(settings.orders_target, GoldenSignals())
    stop = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sig, stop.set)

    while not stop.is_set():
        for name, journey in JOURNEYS.items():
            outcome = "ok"
            started = time.perf_counter()
            with tracer.start_as_current_span(f"cuj {name}") as span:
                try:
                    result = await journey(
                        channel, sku=settings.sku, settle_timeout=settings.settle_timeout_seconds
                    )
                    span.set_attribute("transaction.id", result.transaction_id)
                    logger.info(
                        "cuj.ok", extra={"journey": name, "transaction_id": result.transaction_id}
                    )
                except JourneyError as exc:
                    outcome = "failed"
                    span.set_status(trace.StatusCode.ERROR, str(exc))
                    logger.warning("cuj.failed", extra={"journey": name, "reason": str(exc)})
                except Exception as exc:
                    outcome = "failed"
                    span.set_status(trace.StatusCode.ERROR, type(exc).__name__)
                    logger.warning("cuj.failed", extra={"journey": name, "reason": repr(exc)})
                duration.record(
                    time.perf_counter() - started, {"journey": name, "outcome": outcome}
                )
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=settings.interval_seconds)
    await channel.close()


def main() -> None:
    settings = ProberSettings()
    bootstrap(settings)
    asyncio.run(run(settings))


if __name__ == "__main__":
    main()
