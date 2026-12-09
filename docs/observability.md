# Observability

One pipeline, four signals. Services speak OTLP to a single OpenTelemetry Collector; nothing in
the code knows which backend stores what.

```mermaid
flowchart LR
  svc[services] -- OTLP metrics + traces --> col[OTel Collector]
  svc -- JSON on stdout --> col
  svc -- profiles --> pyro[Pyroscope]
  col --> prom[Prometheus\nnative histograms]
  col --> tempo[Tempo]
  col --> loki[Loki]
  prom & tempo & loki & pyro --> grafana[Grafana]
  prom --> am[Alertmanager]
```

## The transaction id

A **transaction id** identifies one business operation — "this checkout" — from the first call
to the last asynchronous side effect. It is different from a trace id: it is chosen by the
caller (or minted at the edge), a human can quote it in a support ticket, and it survives
hops where a trace might be sampled out or broken.

| Where | How it travels |
|---|---|
| gRPC | `x-transaction-id` metadata → OpenTelemetry **baggage** |
| spans | a span processor copies baggage to the `transaction.id` attribute on **every** span |
| logs | a `transaction_id` field on every JSON line |
| events | `detail.metadata.transaction_id`, next to the W3C trace carrier |
| metrics | **never** — an id per request as a label would create one time series per request |

Search by it anywhere:

```
Tempo   { span.transaction.id = "112ca509bd2b4ab78cace858f78df1af" }
Loki    {k8s_namespace_name="shop-prod"} | transaction_id="112ca509bd2b4ab78cace858f78df1af"
```

One checkout is one trace of ~30 spans across three services, through gRPC and the event bus:

![Trace of one checkout](screenshots/grafana-trace.png)

![Logs for the same transaction](screenshots/grafana-logs-by-transaction-id.png)

Traces link to logs and profiles (and latency charts link to traces through exemplars), so the
usual path during an incident is *dashboard → exemplar → trace → logs of that span → CPU profile
of that span*.

![CPU flame graph](screenshots/grafana-profile-flamegraph.png)

## Metrics: the four golden signals, and nothing else

Seven application metrics. Every label has a small, fixed set of values.

| Signal | Metric | Labels |
|---|---|---|
| Traffic, Errors, Latency | `rpc_server_duration_seconds` (histogram) | `rpc_service`, `rpc_method`, `rpc_grpc_status_code` |
| ″ (as seen by the caller) | `rpc_client_duration_seconds` (histogram) | same |
| ″ (asynchronous work) | `messaging_process_duration_seconds` (histogram) | `event_type`, `outcome` |
| Saturation | `rpc_server_active_requests`, `rpc_server_concurrency_limit` | `rpc_service` |
| Saturation | `messaging_queue_depth` | `messaging_destination_name` |
| User experience | `cuj_duration_seconds` (histogram) | `journey`, `outcome` |

A histogram gives rate (traffic), rate by status (errors) and quantiles (latency) at once, so
there are no separate counters to keep consistent.

**Native histograms.** The SDK emits exponential histograms and Prometheus stores them
natively: one series per label set instead of one per bucket, and bucket boundaries that adapt
to the data. That is what makes `histogram_fraction(0, 1, …)` — "what share of requests took
under one second" — exact enough to be an SLI, without choosing buckets in advance.

**What counts as an error.** Only statuses that are the server's fault burn the error budget:
`UNKNOWN`, `DEADLINE_EXCEEDED`, `UNIMPLEMENTED`, `INTERNAL`, `UNAVAILABLE`, `DATA_LOSS`,
`RESOURCE_EXHAUSTED`. A `NOT_FOUND` is the service working correctly. The list lives in
`shopkit/rpc/errors.py` and is mirrored in the SLO rules.

![Golden signals dashboard](screenshots/grafana-golden-signals.png)

## SLI, SLO, SLA, CUJ

| Term | Meaning here |
|---|---|
| **CUJ** — critical user journey | something a user must be able to do: *check out*, *be told a payment was declined* |
| **SLI** — indicator | a ratio of good events to all events, measured from the metrics above |
| **SLO** — objective | the target for an SLI over 28 days. Internal. Missing it changes priorities |
| **Error budget** | `1 − SLO`: how much failure is allowed. Spent by incidents *and* by risky releases |
| **SLA** — agreement | the looser promise made to customers. Breaking it has consequences outside the team |

| SLO | SLI (good / valid) | dev SLO · SLA | prod SLO · SLA |
|---|---|---|---|
| `orders-availability` | orders RPCs without a server-fault status | 99 % · 95 % | 99.9 % · 99.5 % |
| `orders-latency` | `PlaceOrder` answered within 1 s | 95 % · 90 % | 99 % · 95 % |
| `checkout-cuj` | synthetic journeys that complete correctly | 95 % · 90 % | 99.5 % · 99 % |
| `payments-processing` | payment events handled without error | 99 % · 95 % | 99.9 % · 99.5 % |

The SLI **definitions** are shared (`infra/k8s/observability/rules/slo.yaml`); the **targets**
are per environment (`infra/k8s/apps/overlays/<env>/slo-objectives.yaml`), because dev is
allowed to be worse than prod. Adding an SLO is two recording rules and one target per
environment — windows, burn rates, budgets and alerts are derived generically.

![SLO dashboard, prod](screenshots/grafana-slo-prod.png)

### The journeys are code

`tools/cuj` implements each journey once and runs it two ways:

- **`cuj-prober`** — a Deployment in each environment that runs the journeys every few seconds
  and records `cuj_duration_seconds`. It is the SLI for `checkout-cuj`: it tells you the product
  works even at 3 a.m. with no customers.
- **`cuj-check`** (`task test:cuj`) — one run, exit code 0 or 1. It is the **gate** before
  promoting to prod.

## Alerts

Alerts page on **symptoms that threaten an SLO**, not on causes.

| Alert | Fires when | Severity |
|---|---|---|
| `SLOErrorBudgetBurnFast` | burning ≥ 14.4× (1h and 5m) or ≥ 6× (6h and 30m) | page |
| `SLOErrorBudgetBurnSlow` | burning ≥ 3× (1d and 2h) or ≥ 1× (3d and 6h) | ticket |
| `SLAAtRisk` | 28-day compliance is below the **SLA** | page |
| `SLINoData` | an SLO has a target but no measurements | ticket |
| `RpcServerNearConcurrencyLimit`, `EventQueueBacklog`, `ContainerNearMemoryLimit` | saturation: trouble before it becomes errors | ticket |

A burn rate of 1× spends exactly the whole budget in 28 days; 14.4× spends 2 % of it in an
hour. Requiring a long **and** a short window means an alert fires quickly, and stops quickly
once the problem is fixed.

During `task chaos:inventory-down` on dev:

![SLO dashboard during the game day](screenshots/grafana-slo-dev.png)

![Prometheus alerts](screenshots/prometheus-slo-alerts.png)

![Alertmanager](screenshots/alertmanager.png)

Every alert links to its [runbook](operations/runbooks.md) and to the SLO dashboard.
