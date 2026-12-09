# Troubleshooting

For alerts, use the [runbooks](runbooks.md). This page is for the lab itself.

## Bringing the lab up

| Symptom | Cause and fix |
|---|---|
| `floci:up` fails: port already allocated | another process owns 4566. Set `FLOCI_PORT=<free port>` in `.env` |
| Terraform: connection refused, or resources "already exist" after a reboot | floci keeps state in memory. After its container restarts: `task down`, then `task up` |
| EKS node group fails to create | `EKS_NODE_INSTANCE_TYPE` is not in floci's EC2 catalog. `m7i.2xlarge` works |
| `*.localhost:8088` does not answer | the `shop-edge` container is not running (`docker compose up -d edge`), or Traefik is not healthy yet (`task status`) |
| Applications `root`, `shop-*`, `docs` are `Unknown` | Gitea has no repository yet. `task gitea:ship` |
| Pods in `ImagePullBackOff` with tag `bootstrap` | nothing has been released yet. `task release` (and `task docs:release` for the docs) |
| Pods `Pending` | the node is full. Raise `EKS_NODE_INSTANCE_TYPE` and recreate, or scale something down in Git |

## Delivering

| Symptom | Cause and fix |
|---|---|
| I pushed, nothing deployed | Argo CD deploys **commits**. Is the change committed? Did the pipeline pin a tag (`deploy: …` commit in Gitea)? Argo CD polls every 30 s |
| `images:push` says "already in ECR — skipped" | tags are immutable and the tag is the commit SHA. Commit first, then release |
| `git:publish` fails with unrelated histories | the lab's Gitea holds a different history. `task gitea:ship` once (force-push), then retry |
| A manual `kubectl` change disappears | self-heal. Change Git instead |
| The pipeline does not start | the runner is not running (`task ci:runner`), or the push only touched ignored paths |
| Pipeline fails at *Generated stubs are up to date* | `task proto:gen` and commit |
| Promotion refused by the gate | that is the gate working. `task test:cuj` shows which journey fails |

## Observability

| Symptom | Cause and fix |
|---|---|
| Dashboards empty right after start | metrics are exported every 15 s and rules evaluate every 30 s; give it two minutes |
| No traces or metrics from one service | its log should start with `telemetry.enabled`. Then `kubectl -n observability logs deploy/otel-collector` |
| A trace stops at the event bus | the consumer did not find `detail.metadata.trace` — is the publisher using `shopkit`'s `EventBridgePublisher`? |
| Logs have no `transaction_id` label | the line is not JSON (a crash before logging was configured, or a raw `print`) |
| An SLO shows no value | no events for that SLI in the window — see [SLI no data](runbooks.md#sli-no-data) |
| Prod `orders-latency` burns while idle | the emulator shares your CPU: image builds slow `PlaceOrder` past 1 s. Expected on a laptop; loosen the target in the prod overlay if it bothers you |

## Useful commands

```bash
task status
kubectl -n argocd get applications
kubectl -n shop-dev describe pod -l app.kubernetes.io/name=orders
kubectl -n shop-dev logs deploy/orders | grep '"level": "ERROR"'

# what is waiting in a queue / a dead-letter queue
aws --endpoint-url http://localhost:${FLOCI_PORT:-4566} sqs get-queue-attributes \
  --queue-url http://localhost:${FLOCI_PORT:-4566}/000000000000/shop-dev-payments-order-events-dlq \
  --attribute-names ApproximateNumberOfMessages
```
