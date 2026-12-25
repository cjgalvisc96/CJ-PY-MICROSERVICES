# Rule: Architecture

Enforced by `task check:architecture` (import-linter contracts in `pyproject.toml`) where a tool
can check it; non-negotiable either way.

## Layers (per service: `orders`, `inventory`, `payments`)

```
presentation | infrastructure  →  application  →  domain
```

- `domain/` — aggregates, value objects, domain events, repository protocols. Pure Python: no
  `grpc`, `boto3`, `botocore`, `opentelemetry`, `pydantic`, `dependency_injector`, `shop`.
- `application/` — use cases (`execute`), DTOs, ports for other services (`ports.py`). No `grpc`,
  `boto3`, `botocore`, `shop`.
- `infrastructure/` — adapters that implement domain/application ports (DynamoDB, gRPC clients).
- `presentation/` — inbound transports: `grpc_api.py` (servicer) and `event_handlers.py`. They
  translate and delegate; no business rules.
- `container.py` (dependency-injector) and `main.py` are the only modules that import across all
  layers. `presentation` and `infrastructure` do not import each other.

## Keep it simple

- Each layer has **one file per kind of thing**: `domain/{entities,events,exceptions,
  repositories}.py`, `application/{dto,commands,queries,ports}.py`,
  `infrastructure/{repositories,gateways}.py`. A helper shared by several use cases gets its own
  module (`lookup.py`, `stock_updates.py`). Split a file by aggregate only when it grows past a few
  hundred lines.
- No re-exporting `__init__.py`: import from the module that defines the name.
- Aggregate ids are `<prefix>-<uuid>` strings (`OrderId.prefix = "order"`), built on
  `shopkit.domain.entities.EntityId`. To other services an id is an opaque string.
- Providers every service needs (signals, SQS client, event publisher) come from
  `shopkit/container.py`; each service's `build_container(settings)` is its composition root.
- Do not add a layer, base class, port or setting until something needs it.

## Service independence

- A service never imports another service ("Services are independent" contract, and
  `tests/architecture/`, which finds the services by itself). `shopkit` never imports a service.
- Services share exactly three things: generated stubs (`libs/contracts`, package `shop`),
  integration events, and the `shopkit` kernel. `shopkit` holds no business concept.
- Each DynamoDB table and each SQS queue has one owning service.
- Sync (gRPC) only when the caller cannot proceed without the answer; otherwise publish an event.
- `v1` protos and published event payloads evolve additively. Edit `proto/`, run `task proto:gen`,
  never hand-edit `libs/contracts`.

## Events

- A use case persists, then `publisher.publish_all(aggregate.pull_events())`.
- Envelope (`shopkit/messaging/envelope.py`): business payload in `data`, transaction id and trace
  carrier in `metadata`. Routing is EventBridge rules → one SQS queue per consumer, with a DLQ.
- Delivery is at-least-once: every handler is idempotent. A failed step after a side effect has a
  compensating event.

## Design discipline

A new service, port, event or abstraction needs a present consumer. The principles are in
`coding-style.md`; telemetry and delivery rules are in `operations.md`.
