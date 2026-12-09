# Services

Three deployables plus a prober. Each is one workspace package, one image, one Deployment.

## orders

The only service a client talks to. It owns the order lifecycle.

```mermaid
stateDiagram-v2
  [*] --> PENDING: PlaceOrder (stock reserved)
  PENDING --> CONFIRMED: PaymentAuthorized
  PENDING --> REJECTED: PaymentDeclined
  CONFIRMED --> [*]
  REJECTED --> [*]
```

| | |
|---|---|
| Exposes | gRPC `shop.orders.v1.OrderService` — `PlaceOrder`, `GetOrder` |
| Calls | `inventory.ReserveStock` (gRPC, 2 s deadline) |
| Consumes | `PaymentAuthorized`, `PaymentDeclined` from `shop-<env>-orders-payment-events` |
| Publishes | `OrderPlaced`, `OrderConfirmed`, `OrderRejected` |
| Stores | DynamoDB `shop-<env>-orders` |

`PlaceOrder` does three things in order: reserve stock, store the order as `PENDING`, publish
`OrderPlaced`. If the reservation fails nothing is stored. Settling is idempotent: a second
`PaymentAuthorized` for an already confirmed order changes nothing.

## inventory

Owns stock levels and reservations.

| | |
|---|---|
| Exposes | gRPC `shop.inventory.v1.InventoryService` — `ReserveStock`, `GetStock` |
| Consumes | `OrderRejected` from `shop-<env>-inventory-order-events` → releases the reservation |
| Stores | DynamoDB `shop-<env>-inventory-stock`, `shop-<env>-inventory-reservations` |

A reservation is all-or-nothing across the order's lines and is keyed by order id, so a retried
`ReserveStock` for the same order does not reserve twice. Stock items carry a version; concurrent
writers are resolved by optimistic locking with a bounded retry.

Seeded stock (Terraform): `SKU-COFFEE` (effectively unlimited — the prober uses it), `SKU-TEA`
(500), `SKU-RARE` (0, for trying the out-of-stock path).

## payments

A worker with no API. It turns an `OrderPlaced` into a payment decision.

| | |
|---|---|
| Consumes | `OrderPlaced` from `shop-<env>-payments-order-events` |
| Publishes | `PaymentAuthorized`, `PaymentDeclined` |
| Stores | DynamoDB `shop-<env>-payments` |

There is no real card network. The decision rule stands in for one:

| Condition | Outcome |
|---|---|
| `payment_token` starts with `tok_declined` | declined — "card declined" |
| amount above `APPROVAL_LIMIT_CENTS` (default 500 000) | declined — "amount exceeds approval limit" |
| otherwise | authorized |

One payment per order: a redelivered `OrderPlaced` finds the stored payment and re-announces the
same decision instead of charging again.

## cuj (prober and gate)

`tools/cuj` holds the critical user journeys as code and ships as one image with two commands:

| Command | Runs as | Purpose |
|---|---|---|
| `cuj-prober` | Deployment in each environment | runs every journey every 5 s, records `cuj_duration_seconds` — the SLI for `checkout-cuj` |
| `cuj-check` | one-off pod (`task test:cuj`) | runs every journey once; exit code is the promotion gate |

| Journey | Does | Passes when |
|---|---|---|
| `checkout` | places an order for `SKU-COFFEE` | the order becomes `CONFIRMED` within 15 s |
| `declined_payment` | places an order with a `tok_declined` token | the order becomes `REJECTED` within 15 s |
