# Decisions

Short records of the choices that shaped this repository, and what each one costs.

## 1. Synchronous for questions, events for facts

`orders → inventory` is a gRPC call because the customer needs the answer before the response.
Payment and everything after it are events, because nobody is waiting and the work must survive
a restart. **Cost:** an order is briefly `PENDING`, and declined payments need a compensation
(release the stock) instead of a rollback.

## 2. EventBridge → SQS, never EventBridge → service

Each consumer owns a queue fed by a rule. The queue gives retries, a dead-letter queue,
back-pressure and a backlog you can measure (`messaging_queue_depth`). **Cost:** two resources
per subscription, and at-least-once delivery — every handler must be idempotent.

## 3. A shared kernel library, not a shared service

`libs/shopkit` holds what every service must do the *same* way: telemetry, the event envelope,
gRPC interceptors, DDD base types. **Cost:** a change to it redeploys everything, so it must
stay small and free of business logic. Services never import each other — import-linter
enforces it.

## 4. A transaction id in addition to the trace id

Traces can be sampled, and trace ids are assigned by the system. The transaction id is supplied
by the caller, always present, and is the one identifier support and engineering share.
**Cost:** one more thing to propagate — done once, in `shopkit`, via OpenTelemetry baggage.

## 5. Seven metrics

Only what feeds an SLO or a saturation alert is a metric; everything else is a span attribute
or a log field, where high cardinality is free. **Cost:** you cannot chart "orders per
customer" from Prometheus — ask Tempo or Loki. **Benefit:** a metrics bill that grows with the
number of services, not the number of users.

## 6. Native histograms through OTLP

No bucket boundaries to choose, far fewer series, and SLIs at any threshold after the fact.
**Cost:** needs a recent Prometheus with the feature enabled, and PromQL written for native
histograms (`histogram_count`, `histogram_fraction`).

## 7. SLO definitions shared, targets per environment

One generic rule set derives windows, burn rates, budgets and alerts from two series per SLO.
Targets are data in each overlay. **Cost:** the rules are abstract; **benefit:** adding an SLO
is a few lines, and dev and prod cannot drift in *how* they measure.

## 8. Pull-based delivery; the image tag in Git is the deploy API

CI builds and commits; Argo CD applies. **Cost:** a deploy takes up to the polling interval
longer, and the pipeline writes to the repository it was triggered from (guarded by path
filters and `[skip ci]`). **Benefit:** no cluster credentials in CI, an audit log for free,
rollback by `git revert`.

## 9. floci instead of real AWS, plain manifests instead of an abstraction

Terraform and the Kubernetes manifests are the real thing, pointed at an emulator; the
emulator-specific parts are confined to the provider endpoints and one kustomize component.
**Cost:** IAM is not enforced locally (services use static test credentials), and emulator
latency is not AWS latency — the latency SLO threshold is sized for the lab.

## 10. Lab secrets in Git

So that `task up` is the whole installation. **Never** do this outside a lab; see the
replacement table in [Delivery](../delivery.md#from-lab-to-real-aws).

## 11. Aggregate ids carry a prefix

An id is `order-<uuid>` or `payment-<uuid>`, so a log line, a DynamoDB key or an event says what
it identifies, and one aggregate's id is never accepted as another's. **Cost:** bare-UUID ids
stored before this change are refused, and events in flight that carry them end in the DLQ:
drain the queues and recreate or migrate the `orders` and `payments` tables when deploying it.

New ids use UUID version 7, which grows with time, so ids sort in the order they were created. Ids
that carry a version 4 UUID stay valid.
