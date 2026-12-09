# Runbooks

Start from the **SLOs and error budgets** dashboard
(<http://grafana.localhost:8088/d/shop-slo>), pick the environment, and find the SLO that is
burning. Then follow the section for the alert you received.

Useful commands:

```bash
task status                       # Argo CD applications and pods
task logs SVC=orders ENV=prod     # tail a service
task test:cuj ENV=prod            # are the journeys working right now?
```

## SLO burn

**Alerts:** `SLOErrorBudgetBurnFast` (page), `SLOErrorBudgetBurnSlow` (ticket).

The error budget for `{{slo}}` is being spent faster than the SLO allows. Fast burn means
users are affected **now**.

1. **Scope.** On the SLO dashboard: which SLO, which environment, since when? Does the start
   line up with a deploy commit in Gitea (`deploy: <sha> to <env>`)?
2. **If it started with a deploy — roll back first, diagnose after.** `git revert <deploy
   commit>` and push. Argo CD restores the previous images within a minute.
3. **Otherwise, find the failing hop** on the *Golden signals* dashboard:

    | SLO | Look at |
    |---|---|
    | `orders-availability` | *RPCs by gRPC status*. `UNAVAILABLE` → a dependency of orders (inventory, DynamoDB, EventBridge). `RESOURCE_EXHAUSTED` → see [Saturation](#saturation) |
    | `orders-latency` | *RPC latency* and *Dependency latency seen by the caller*: is `orders → ReserveStock` slow, or orders itself? |
    | `checkout-cuj` | which `journey` fails, and where: a failed `PlaceOrder` is the two SLOs above; a journey that times out waiting to settle is the event path — *Event backlog* and *Event handling error ratio* |
    | `payments-processing` | payments logs for `event.failed`; the DLQ `shop-<env>-payments-order-events-dlq` |

4. **Go from the chart to one request.** Click an exemplar (a dot on the latency chart), or
   take a failing `transaction_id` from the prober:

    ```
    {service_name="cuj-prober", k8s_namespace_name="shop-prod"} | event="cuj.failed"
    ```

    Open the trace: the span marked as error is the failing hop, and *Logs for this span* shows
    what that service said.
5. **Mitigate**, then confirm: `task test:cuj ENV=<env>` passes and the 5-minute burn rate falls
   below 1. The alert resolves on its own once the short window is clean.
6. **Afterwards.** If more than a quarter of the 28-day budget went in one incident, write a
   review. If the budget is exhausted, stop feature releases to that environment until it
   recovers — that is what the budget is for.

## SLA at risk

**Alert:** `SLAAtRisk` (page).

Measured compliance over 28 days is below the **external commitment**, not only the internal
target. The technical response is the same as [SLO burn](#slo-burn); in addition:

1. Tell whoever owns the customer relationship **now** — they should not learn it from a
   customer.
2. Freeze risky changes to that environment.
3. The alert clears only as bad minutes leave the 28-day window, which can take days. Silence it
   in Alertmanager with a comment once the cause is fixed and the burn rate is below 1.

## SLI no data

**Alert:** `SLINoData` (ticket).

An SLO has a target but nothing is being measured. Silence is not health.

| SLO | Usual cause |
|---|---|
| `checkout-cuj` | the `cuj-prober` Deployment is down, or cannot export telemetry |
| `orders-*` | no traffic at all — is the prober running? is the orders Service selecting pods? |
| `payments-processing` | no `OrderPlaced` events are arriving: orders is failing before it publishes (check `orders-availability`), or the EventBridge rule / queue is missing (`task tf:plan`) |
| every SLO at once | the telemetry pipeline: `kubectl -n observability logs deploy/otel-collector`, then Prometheus → Status → Targets |

## Saturation

**Alerts:** `RpcServerNearConcurrencyLimit`, `EventQueueBacklog`, `ContainerNearMemoryLimit`
(tickets — they fire **before** users are hurt).

- **`RpcServerNearConcurrencyLimit`** — in-flight RPCs are close to `GRPC_MAX_CONCURRENT_RPCS`
  (64); beyond it callers get `RESOURCE_EXHAUSTED`. If latency rose first, a slow dependency is
  holding requests open: fix that. If traffic rose, add replicas in the overlay.
- **`EventQueueBacklog`** — consumers are slower than producers. Check the consumer's
  *Event handling latency* and error ratio (a failing handler redelivers the same messages
  forever until the DLQ). Scale the consumer, or raise `CONSUMER_CONCURRENCY`.
- **`ContainerNearMemoryLimit`** — the next step is an OOM kill. Open the service in Pyroscope
  and compare with last week before raising the limit: a leak needs a fix, not a bigger limit.

All changes go through Git: edit `infra/k8s/apps/overlays/<env>`, commit, push.

## Game day

```bash
task chaos:inventory-down     # partition inventory in dev
task chaos:inventory-up       # heal
```

Expected: `PlaceOrder` returns `UNAVAILABLE` → `orders-availability` and `checkout-cuj` burn →
`SLOErrorBudgetBurnFast` fires after roughly ten minutes (the 1-hour window must agree with the
5-minute one) → `SLINoData` for `payments-processing`, because no orders reach payments. Use it
to practise the steps in [SLO burn](#slo-burn).
