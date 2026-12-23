# gRPC API

Contracts live in `proto/` and are the source of truth; the Python stubs in `libs/contracts`
are generated (`task proto:gen`) and CI fails if they are stale (`task proto:check`).

## shop.orders.v1.OrderService

| RPC | Request | Response |
|---|---|---|
| `PlaceOrder` | `customer_id`, `lines[] {sku, quantity, unit_price_cents}`, `currency`, `payment_token` | `order` |
| `GetOrder` | `order_id` | `order` |

`order`: `order_id`, `customer_id`, `lines[]`, `total_cents`, `currency`, `status`
(`ORDER_STATUS_PENDING` · `CONFIRMED` · `REJECTED`), `rejection_reason`.

An `order_id` has the form `order-<uuid>`. Treat it as opaque; any other format is refused with
`INVALID_ARGUMENT`.

`PlaceOrder` returns as soon as stock is reserved, with status `PENDING`. Poll `GetOrder` until
the status settles — payment is asynchronous.

## shop.inventory.v1.InventoryService

Internal: called by `orders`, not by clients.

| RPC | Request | Response |
|---|---|---|
| `ReserveStock` | `order_id`, `lines[] {sku, quantity}` | `reservation_id` |
| `GetStock` | `sku` | `sku`, `available`, `reserved` |

## Metadata

| Key | Direction | Meaning |
|---|---|---|
| `x-transaction-id` | request | your id for this business operation. Optional — one is generated if absent |
| `x-transaction-id` | response (initial metadata) | the id in effect; quote it when asking for help |

## Status codes

Domain errors are mapped to statuses in one place (`shopkit.rpc.errors`); servicers never build
statuses by hand, and internal error text never reaches the client.

| Status | When | Burns the error budget |
|---|---|---|
| `INVALID_ARGUMENT` | empty order, non-positive quantity, unknown SKU in an order, malformed order id | no |
| `NOT_FOUND` | `GetOrder` / `GetStock` for something that does not exist | no |
| `FAILED_PRECONDITION` | not enough stock | no |
| `UNAVAILABLE` | a dependency (inventory, AWS) cannot be reached | **yes** |
| `RESOURCE_EXHAUSTED` | more than 64 RPCs in flight on one replica | **yes** |
| `DEADLINE_EXCEEDED`, `INTERNAL`, `UNKNOWN` | timeouts and bugs | **yes** |

## Try it

Servers expose gRPC reflection and the standard health service.

```bash
kubectl -n shop-dev port-forward svc/orders 55051:50051 &

grpcurl -plaintext -H 'x-transaction-id: demo-001' -d '{
  "customer_id": "c-1", "currency": "USD", "payment_token": "tok_ok",
  "lines": [{"sku": "SKU-COFFEE", "quantity": 1, "unit_price_cents": 450}]
}' localhost:55051 shop.orders.v1.OrderService/PlaceOrder

grpcurl -plaintext -d '{"order_id": "<id from above>"}' \
  localhost:55051 shop.orders.v1.OrderService/GetOrder
```

Then search for `demo-001` in Tempo and Loki ([Observability](../observability.md#the-transaction-id)).
Use `"payment_token": "tok_declined_x"` to see the rejection path, or `SKU-RARE` for
`FAILED_PRECONDITION`.
