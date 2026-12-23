# Events

Integration events go to the environment's EventBridge bus (`shop-<env>`). A rule per
subscription forwards matching events to the consumer's SQS queue.

## Catalog

| `detail-type` | `source` | Payload (`detail.data`) | Consumers |
|---|---|---|---|
| `OrderPlaced` | `shop.orders` | `order_id`, `customer_id`, `total_cents`, `currency`, `payment_token` | payments |
| `OrderConfirmed` | `shop.orders` | `order_id` | — (available to future consumers) |
| `OrderRejected` | `shop.orders` | `order_id`, `reason` | inventory |
| `PaymentAuthorized` | `shop.payments` | `order_id`, `payment_id`, `amount_cents`, `currency` | orders |
| `PaymentDeclined` | `shop.payments` | `order_id`, `payment_id`, `reason` | orders |

Payloads are a public contract: **add fields, never rename or remove them.**
Ids are opaque strings with a prefix that says what they identify: `order-<uuid>`, `payment-<uuid>`.

## Envelope

```json
{
  "source": "shop.orders",
  "detail-type": "OrderPlaced",
  "detail": {
    "metadata": {
      "event_id": "0b6f…",
      "occurred_at": "2026-12-09T18:24:38+00:00",
      "transaction_id": "2d1250c3320b4cfcb5da2aa1f474a948",
      "trace": { "traceparent": "00-d8feb90f…-7dfe1d6f…-01" }
    },
    "data": { "order_id": "…", "customer_id": "…", "total_cents": 450, "currency": "USD", "payment_token": "tok_ok" }
  }
}
```

## Routing

| Queue | Receives | Dead-letter queue |
|---|---|---|
| `shop-<env>-payments-order-events` | `OrderPlaced` | `…-dlq` |
| `shop-<env>-orders-payment-events` | `PaymentAuthorized`, `PaymentDeclined` | `…-dlq` |
| `shop-<env>-inventory-order-events` | `OrderRejected` | `…-dlq` |

Buses, rules, queues and their policies are declared in
`infra/terraform/modules/event-bus` and instantiated per environment.

## Delivery guarantees, and what they ask of a handler

- **At least once.** A message is deleted only after its handler returns. Handlers must be
  idempotent — every one in this repository is, and has a test that delivers the event twice.
- **No ordering.** Handlers decide from stored state, not from arrival order.
- **Retries, then the DLQ.** A handler that raises leaves the message for redelivery; after
  three receives SQS moves it to the dead-letter queue. Unknown event types are acknowledged
  and logged, not retried.
- **Bounded concurrency.** `CONSUMER_CONCURRENCY` (default 4) messages are handled at once per
  replica; `messaging_queue_depth` shows whether that is enough.

## Adding an event

1. Define it in the publisher's `domain/events.py` (a frozen dataclass extending `DomainEvent`).
2. Raise it from the aggregate; the use case publishes the aggregate's pending events.
3. To consume it: add the rule → queue subscription in Terraform, and a handler in the
   consumer's `presentation/event_handlers.py`.
4. Add it to the table above.
