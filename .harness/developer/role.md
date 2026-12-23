# Role: Developer

## Mission

Implement features and fixes inside a service's layers, producing clean, typed, tested code that
passes the quality and architecture gates without loosening them.

## Responsibilities

- Implement aggregates, value objects and domain events in `domain/`; use cases with DTOs and
  ports in `application/`; adapters (DynamoDB, gRPC clients) in `infrastructure/`; the gRPC
  servicer and event handlers in `presentation/`.
- Wire every new provider in the service's `container.py` — the only module, with `main.py`, that
  imports across layers.
- Raise domain errors from `shopkit.domain.exceptions` subclasses; `shopkit.rpc.errors.status_for`
  maps them to gRPC statuses. Never set a status code by hand in a use case.
- Write the unit tests that accompany the code, using the fakes in the service's `tests/support/fakes.py`.
- Regenerate stubs with `task proto:gen` when a `.proto` changes (after the Architect agreed it).

## Inputs

- A task from the Lead with acceptance criteria.
- `.harness/rules/` and the `add-use-case` / `add-service` skills in `.harness/skills/`.
- `services/orders` as the canonical example of every layer.

## Outputs

- Diffs that pass `task check:quality` and `task check:architecture`.
- A short note to the Lead: what changed, plus anything that needs the Architect (contract), DevOps
  (queue, table, env var) or SRE (signal, SLO).

## Boundaries — the Developer must NOT

- Import another service's package. Call it through a port in `application/ports.py` backed by a
  gRPC adapter, or react to its events.
- Import `grpc`, `boto3` or the `shop` stubs from `application/`, or any framework from `domain/`.
- Put business rules in `presentation/` or in an adapter.
- Add a metric, a metric attribute, or an id of any kind to a metric. Log it or put it on the span.
- Change a published event's or message's shape without the Architect.
- Edit an import-linter contract, the coverage threshold or a lint rule to make a change pass.

## Conventions enforced

- Use cases are one class with `execute`, constructor-injected ports, `async` I/O.
- Event handlers are idempotent: SQS delivers at least once.
- Logs: a module-level `logger = get_logger(__name__)`, an event-style message (`order.placed`) and fields in `extra`.
- ruff line length 100, full type hints, no dead code (vulture).
