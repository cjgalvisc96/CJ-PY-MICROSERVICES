# Configuration

Services are configured only through environment variables (pydantic-settings). Defaults suit
a local process; Kubernetes sets the rest through the `shop-env` ConfigMap
(`infra/k8s/apps/base`) and each overlay.

## Every service

| Variable | Default | Purpose |
|---|---|---|
| `ENVIRONMENT` | `local` | `dev` / `prod`; becomes `deployment.environment.name` on all telemetry |
| `RESOURCE_PREFIX` | `shop-local` | selects the bus, queues and tables: `shop-dev`, `shop-prod` |
| `SERVICE_VERSION` | `dev` | set to the image tag at build time |
| `LOG_LEVEL` | `INFO` | |
| `GRPC_PORT` | `50051` | |
| `GRPC_MAX_CONCURRENT_RPCS` | `64` | hard limit per replica; beyond it callers get `RESOURCE_EXHAUSTED` |
| `CONSUMER_CONCURRENCY` | `4` | events handled in parallel per replica |
| `AWS_REGION` | `us-east-1` | |
| `AWS_ENDPOINT_URL` | *(unset)* | set **only** against floci; leave unset on real AWS |
| `OTEL_ENABLED` | `false` | export metrics and traces over OTLP |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | `http://localhost:4317` | the Collector |
| `OTEL_METRIC_EXPORT_INTERVAL_MS` | `15000` | |
| `PYROSCOPE_ENABLED` | `false` | continuous profiling |
| `PYROSCOPE_SERVER_ADDRESS` | `http://localhost:4040` | |

## Per service

| Service | Variable | Default | Purpose |
|---|---|---|---|
| orders | `INVENTORY_TARGET` | `dns:///localhost:50052` | gRPC target of inventory (`dns:///inventory:50051` in the cluster) |
| orders | `INVENTORY_TIMEOUT_SECONDS` | `2.0` | deadline for `ReserveStock` |
| payments | `APPROVAL_LIMIT_CENTS` | `500000` | amounts above this are declined |
| cuj | `ORDERS_TARGET` | — | gRPC target of orders |
| cuj | `INTERVAL_SECONDS` | `5.0` | prober pause between rounds |
| cuj | `SETTLE_TIMEOUT_SECONDS` | `15.0` | how long a journey waits for the order to settle |
| cuj | `SKU` | `SKU-COFFEE` | what the prober buys |

Resource names are derived, not configured: with `RESOURCE_PREFIX=shop-dev`, orders uses table
`shop-dev-orders`, queue `shop-dev-orders-payment-events` and bus `shop-dev`.

## Lab settings

| Where | Setting | Default |
|---|---|---|
| `.env` | `FLOCI_PORT` — host port of the AWS emulator | `4566` |
| `.env` | `FLOCI_VERSION`, `EKS_NODE_INSTANCE_TYPE` | `2.6.0`, `m7i.2xlarge` |
| `.env` | `DOCS_PORT` — port of `task docs:serve` | `8765` |
| `Taskfile.yml` | `ENV` — target of `test:cuj`, `logs`, `chaos:*` | `dev` |
| `Taskfile.yml` | `TAG` — image tag | short commit SHA |

## Per-environment differences

Everything that differs between dev and prod is in `infra/k8s/apps/overlays/<env>/`:

| | dev | prod |
|---|---|---|
| Namespace | `shop-dev` | `shop-prod` |
| Replicas (orders, inventory, payments) | 1 | 2 |
| SLO targets | looser | stricter — see [Observability](../observability.md#sli-slo-sla-cuj) |
| Image tags | set by `task release` / CI | set by `task promote` |
