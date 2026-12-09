"""One-shot CUJ run: the release gate (`task test:cuj`). Exit code 0 only if every journey passes.

Runs from inside the target namespace (same image as the prober), so it exercises exactly the
network path the services use.
"""

import asyncio
import os
import sys

import grpc

from cuj.journeys import JOURNEYS, JourneyError


async def run_all(target: str) -> list[str]:
    """Run every journey once; return one human-readable line per failure."""
    failures: list[str] = []
    async with grpc.aio.insecure_channel(target) as channel:
        for name, journey in JOURNEYS.items():
            try:
                result = await journey(channel)
                print(
                    f"PASS {name:18} {result.seconds:.2f}s  transaction_id={result.transaction_id}"
                )
            except (JourneyError, grpc.aio.AioRpcError) as exc:
                failures.append(f"{name}: {exc}")
                print(f"FAIL {name:18} {exc}")
    return failures


def main() -> None:
    target = os.environ.get("ORDERS_TARGET", "dns:///localhost:50051")
    sys.exit(1 if asyncio.run(run_all(target)) else 0)
