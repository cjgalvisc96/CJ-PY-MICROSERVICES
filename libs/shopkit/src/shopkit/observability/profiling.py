"""Continuous profiling with Pyroscope (CPU, sampled; cheap enough to leave on in prod)."""

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from shopkit.config import ServiceSettings

logger = logging.getLogger("shopkit.profiling")


def setup_profiling(settings: ServiceSettings) -> None:
    if not settings.pyroscope_enabled:
        return
    import pyroscope

    pyroscope.configure(
        application_name=settings.service_name,
        server_address=settings.pyroscope_server_address,
        sample_rate=100,
        gil_only=True,
        tags={"env": settings.environment, "namespace": "shop"},
    )
    logger.info("profiling.enabled", extra={"pyroscope": settings.pyroscope_server_address})
