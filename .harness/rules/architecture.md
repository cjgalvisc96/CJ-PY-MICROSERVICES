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

## Telemetry

- The transaction id (`x-transaction-id` → baggage `transaction.id`) is a span attribute and a log
  field. It is **never** a metric label; neither is any other id.
- The golden-signal instruments in `shopkit/observability/metrics.py` are the complete metric set.
  Attribute values must be enumerable at build time. No new metric without an SLO, alert or panel
  that consumes it.
- `SERVER_FAULT_CODES` (`shopkit/rpc/errors.py`) defines which gRPC statuses burn the error
  budget. It must stay mirrored in the status-code regex in
  `infra/k8s/observability/rules/slo.yaml`; change both in one commit.
- Services do not instrument themselves: the interceptors and consumer in `shopkit` do it.

## Delivery

- Pull-based only. Never `kubectl apply/edit/scale` in `shop-dev` / `shop-prod`: change the
  manifests in Git, Argo CD syncs (and self-heals drift).
- Image tags are immutable (ECR enforces it). A new build is a new tag; prod receives only tags
  that ran in dev (`task promote`).
- Environment differences live only in `infra/k8s/apps/overlays/<env>`.
- Cloud resources are Terraform (`infra/terraform`); cluster state is Kustomize/Helm via Argo CD.

## Design discipline

A new service, port, event or abstraction needs a present consumer. The principles are in
`coding-style.md`.
