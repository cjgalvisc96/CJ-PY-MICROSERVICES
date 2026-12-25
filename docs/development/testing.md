# Testing

```bash
task test:unit                 # domain, use cases, presentation
task test:unit -- -k reserve   # a subset
task test:integration          # adapters, in-process gRPC, wiring, journeys
task test:all                  # everything
task test:coverage             # everything, with the 97 % gate
```

No Docker, no network, no AWS account: every test runs in-process.

## Tiers

| Tier | Path | What it covers |
|---|---|---|
| Unit | `<package>/tests/unit` | domain, use cases and presentation, with in-memory fakes |
| Integration | `<package>/tests/integration` | adapters, in-process gRPC, container wiring, journeys |
| Architecture | `tests/architecture` | services never import each other, `shopkit` never imports a service, and every service is in the import-linter contracts; every task, link and skill the documents name exists |

## What is tested where

| Layer | How | Example |
|---|---|---|
| domain | plain objects, no I/O | an order cannot be confirmed after it was rejected |
| application | the use case with in-memory fakes of its ports | `PlaceOrder` stores nothing when the reservation fails |
| infrastructure | the adapter against a hand-written fake of the boto3 / gRPC surface it uses | the DynamoDB repository round-trips an aggregate; the gateway maps `FAILED_PRECONDITION` to `OutOfStockError` |
| presentation | servicers and event handlers called directly | a redelivered `PaymentAuthorized` changes nothing |
| `shopkit` plumbing | a **real** in-process gRPC server and client | one trace across the hop; server-fault statuses mark the span as error |
| wiring | each service's `build_container` resolves | a missing provider fails here, not in the cluster |
| journeys | `cuj` against a fake orders API | the gate fails when a journey fails |

Fakes live in `services/<svc>/tests/support/fakes.py` and implement the same ports as the real
adapters.

## Settings worth knowing

- **Parallel.** Four `pytest-xdist` workers, one test module per worker; add `-n0` to debug serially.
- **Random order.** `pytest-randomly` shuffles tests every run; a failure prints the seed —
  reproduce with `task test:all -- --randomly-seed=<seed>` (or `-p no:randomly` to rule order out).
- **Async by default.** `asyncio_mode = auto`: write `async def test_…` with no decorator.
- **Telemetry is asserted, not mocked.** Fixtures in `libs/shopkit/tests/conftest.py` give you
  finished spans and collected metrics from in-memory exporters.
- **Do not race the server.** A gRPC server finishes its span just *after* replying; wait for
  the span (see `finished_server_span` in `test_rpc.py`) instead of asserting immediately.

## The journeys against a real environment

```bash
task test:cuj            # ENV=dev
task test:cuj ENV=prod
```

This starts a one-off pod in the environment's namespace from the deployed prober image and
runs `cuj-check`: the same code and the same network path as production traffic. It is the
gate in `task promote`.

## What is deliberately not here

- **Tests against floci in CI.** The saga across real queues is covered continuously by the
  prober in dev, which is also what gates promotion.
- **Contract tests between services.** The contract is the proto and the event catalog; both
  services compile against the same generated stubs.
