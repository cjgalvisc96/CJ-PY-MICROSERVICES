# Architecture

## The business flow

A customer places an order. Stock is reserved **synchronously** (the customer must know now
whether the item exists); payment is taken **asynchronously** (card networks are slow and
flaky, and the order can wait). If the payment is declined, the reservation is released — a
compensation, not a distributed transaction.

```mermaid
sequenceDiagram
  autonumber
  participant C as client
  participant O as orders
  participant I as inventory
  participant B as EventBridge
  participant P as payments
  C->>O: PlaceOrder (gRPC, x-transaction-id)
  O->>I: ReserveStock (gRPC)
  I-->>O: reserved
  O-->>C: order PENDING
  O-)B: OrderPlaced
  B-)P: (rule → SQS)
  alt authorized
    P-)B: PaymentAuthorized
    B-)O: (rule → SQS)
    Note over O: order CONFIRMED
  else declined
    P-)B: PaymentDeclined
    B-)O: (rule → SQS)
    Note over O: order REJECTED
    O-)B: OrderRejected
    B-)I: (rule → SQS) release the reservation
  end
  C->>O: GetOrder (poll until settled)
```

| Service | Owns | Exposes | Consumes | Publishes |
|---|---|---|---|---|
| `orders` | orders (DynamoDB) | gRPC `OrderService` | `PaymentAuthorized`, `PaymentDeclined` | `OrderPlaced`, `OrderConfirmed`, `OrderRejected` |
| `inventory` | stock, reservations | gRPC `InventoryService` | `OrderRejected` | — |
| `payments` | payments | — (worker) | `OrderPlaced` | `PaymentAuthorized`, `PaymentDeclined` |

Each service has its own tables and its own queue (with a dead-letter queue after three failed
deliveries). No service reads another's data.

## Repository layout

```
proto/                    gRPC contracts (source of truth)
libs/contracts/           generated stubs (task proto:gen)
libs/shopkit/             shared kernel: DDD building blocks, gRPC + messaging + telemetry plumbing
services/{orders,inventory,payments}/
tests/architecture/       service boundaries, checked for whatever services exist
tools/cuj/                critical user journeys: release gate + in-cluster prober
infra/terraform/          AWS resources (applied to floci)
infra/k8s/bootstrap/      what must exist before Argo CD (namespace, DNS rewrite, Argo values)
infra/k8s/gitops/         Argo CD Applications: platform charts + the shop apps
infra/k8s/apps/           the services: kustomize base + overlays/dev, overlays/prod
infra/k8s/observability/  SLO rules, saturation alerts, dashboards
infra/ci/                 Gitea Actions toolbox image + runner config
.gitea/workflows/         CI/CD and promotion pipelines
```

## Inside a service

Every service has the same four layers. Dependencies point inwards only, and
`task check:architecture` (import-linter) fails the build if they do not.

```
services/orders/src/orders/
  domain/           entities.py, events.py, exceptions.py, repositories.py (port)
  application/      commands.py, queries.py, dto.py, ports.py, lookup.py
  infrastructure/   repositories.py (DynamoDB), gateways.py (inventory over gRPC)
  presentation/     gRPC servicer, event handlers
  container.py      wiring (dependency-injector), build_container(settings)
  config.py         settings from environment variables
  main.py           process entry point
```

Each layer has one file per kind of thing, and names are imported from the module that defines
them. What every service needs from AWS and telemetry is wired once, in `shopkit/container.py`.

| Rule (import-linter contract) | Why |
|---|---|
| `presentation`, `infrastructure` → `application` → `domain` | the domain is testable without gRPC, AWS or a database |
| services are independent | a service can be changed, deployed and scaled alone |
| domain is framework-free | business rules do not break on a library upgrade |
| the shared kernel imports no service | `shopkit` stays free of business concepts |
| application knows no transport and no AWS | use cases depend on ports; adapters are swappable (and faked in tests) |

Services integrate only through **contracts**: protobuf for calls, event names + payloads for
events. `orders` reaches `inventory` through an `InventoryGateway` port; the adapter uses the
generated stub.

## The event contract

Events travel in the EventBridge `detail` field in one envelope:

```json
{
  "metadata": {
    "event_id": "…", "occurred_at": "…",
    "transaction_id": "…",
    "trace": { "traceparent": "00-…" }
  },
  "data": { "order_id": "…", "total_cents": 4200 }
}
```

`trace` is a W3C carrier, so the consumer's span continues the producer's trace across the
queue. Consumers are **idempotent** — SQS delivers at least once — and a handler that raises
leaves the message to be redelivered.

## Failure behaviour

| Failure | Behaviour |
|---|---|
| inventory unreachable | `PlaceOrder` returns `UNAVAILABLE`; nothing is stored; counts against the availability SLO |
| out of stock / unknown SKU / invalid request | `FAILED_PRECONDITION` / `NOT_FOUND` / `INVALID_ARGUMENT` — correct answers, **not** SLO errors |
| event handler raises | message redelivered; after 3 attempts it lands in the DLQ |
| more than 64 concurrent RPCs | `RESOURCE_EXHAUSTED` — the server sheds load instead of queueing without bound |
| two writers on the same stock item | optimistic locking with a bounded retry |

## Runtime topology

```mermaid
flowchart TB
  subgraph host[your machine]
    floci[floci · local AWS\nEventBridge SQS DynamoDB ECR]
    subgraph eks[EKS node · k3s]
      argocd[Argo CD] --> platform & shopdev & shopprod
      subgraph platform[platform]
        traefik; dex; gitea; prom[Prometheus + Alertmanager + Grafana]; loki; tempo; pyro[Pyroscope]; otel[OTel Collector]
      end
      subgraph shopdev[shop-dev]
        o1[orders]; i1[inventory]; p1[payments]; c1[cuj-prober]
      end
      subgraph shopprod[shop-prod ×2]
        o2[orders]; i2[inventory]; p2[payments]; c2[cuj-prober]
      end
    end
  end
  gitea -. source of truth .-> argocd
  shopdev & shopprod --> floci
```

Both environments share one cluster and one emulator but nothing else: separate namespaces,
buses, queues and tables (`shop-dev-*`, `shop-prod-*`).
