# Rule: Testing

Enforced by `task test:unit`, `task test:coverage` and `task check:quality`.

## Coverage gate

- Overall coverage must be **>= 97%** (`fail_under` in `pyproject.toml`), branch coverage on.
- The only omitted files are process bootstrap and code that needs a live backend (`*/main.py`,
  `shopkit/observability/telemetry.py`, `profiling.py`, `cuj/prober.py`). Do not grow that list or
  lower the threshold to pass.

## The suite is hermetic

- No Docker, no network, no AWS, no cluster. It runs in seconds on a laptop and in CI.
- Order-independent: `pytest-randomly` shuffles each run. No shared mutable state between tests;
  reproduce an order with `task test:unit -- -p randomly --randomly-seed=<seed>` (printed in the
  header).
- `asyncio_mode = auto`: write `async def test_…`, no decorator.
- `--import-mode=importlib` with an `__init__.py` chain: import test helpers relatively
  (`from .fakes import …`).

## What to test where

| Layer | How |
|-------|-----|
| `domain/` | Directly. Invariants, transitions, recorded events. |
| `application/` | Use case with in-memory fakes of its ports (`tests/fakes.py`, `shopkit.messaging.in_memory`). Happy, edge and failure paths. |
| `infrastructure/` | Adapter against a stubbed boto3 client/table or an in-process gRPC server on `127.0.0.1:0`. Assert the translation both ways, including errors → `DependencyError`. |
| `presentation/` | Call the servicer / handler directly; assert the mapping and the gRPC status for each domain error. |
| `container.py` | A wiring test that resolves every provider (`test_wiring.py`). |
| `shopkit` | Interceptors, consumer, envelope and telemetry with in-memory OTel readers/exporters. |

- Event handlers get a redelivery test: handling the same event twice has one effect.
- Every saga step with a side effect gets a test of its compensation.
- Assert on telemetry where it is the contract: status → metric attribute, transaction id on
  spans and logs, no id in any metric attribute.

## Critical user journeys

- Journeys live in `tools/cuj/src/cuj/journeys.py` and are unit-tested against a fake orders API.
- `task test:cuj ENV=dev|prod` runs `cuj-check` in the target namespace with the deployed prober
  image; exit code 0 only if every journey passes. It is the gate inside `task promote`.
- `cuj-prober` runs the same journeys continuously and feeds the `checkout-cuj` SLO.
- A new user-facing capability extends a journey or adds one to `JOURNEYS`.

## When adding code

- Tests ship in the same change as the code.
- A red test is fixed in the code under test, not by weakening the assertion.
- Prefer a fake that behaves (an in-memory repository) to a mock that records calls.
