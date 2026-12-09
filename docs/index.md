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
| [Architecture](architecture.md) | how the services and the code are organised |
| [Observability](observability.md) | golden signals, the transaction id, SLOs and alerts |
| [Delivery](delivery.md) | how a commit reaches dev and prod |
| [Runbooks](operations/runbooks.md) | what to do when paged |
| [Decisions](adr/README.md) | the trade-offs behind it |
