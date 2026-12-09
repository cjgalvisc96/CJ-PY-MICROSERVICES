# shop

An order-fulfilment system built as a reference for **event-driven microservices that are
operable**: you can trace one customer action across three services, see whether you are meeting
your promises, and ship a change without touching the cluster.

```mermaid
flowchart LR
  client([client / CUJ prober]) -- gRPC --> orders
  orders -- gRPC ReserveStock --> inventory
  orders -- OrderPlaced --> bus{{EventBridge}}
  bus --> payments
  payments -- PaymentAuthorized / Declined --> bus
  bus --> orders
  orders -- OrderRejected --> bus
  bus -- release stock --> inventory
```

| Read | To learn |
|---|---|
| [Getting started](getting-started.md) | how to run it and what to click |
| [Architecture](architecture.md) · [Services](services.md) | how the system and the code are organised |
| [Observability](observability.md) | golden signals, the transaction id, SLOs and alerts |
| [Delivery](delivery.md) | how a commit reaches dev and prod |
| Reference: [API](reference/api.md) · [Events](reference/events.md) · [Configuration](reference/configuration.md) · [Infrastructure](reference/infrastructure.md) · [Tasks](reference/tasks.md) | the facts, in tables |
| Development: [Workflow](development/workflow.md) · [Testing](development/testing.md) · [Agent harness](development/agent-harness.md) | how to change it |
| Operations: [Runbooks](operations/runbooks.md) · [Troubleshooting](operations/troubleshooting.md) | what to do when it breaks |
| [Decisions](adr/README.md) | the trade-offs behind it |

This site is built with MkDocs from `docs/` and published by the same GitOps flow as the
services: `task docs:serve` to preview, `task docs:release` (or a push) to publish at
<http://docs.localhost:8088>.
