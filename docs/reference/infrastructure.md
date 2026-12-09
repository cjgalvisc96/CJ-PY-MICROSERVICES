# Infrastructure

Two declarative layers: **Terraform** for AWS resources, **Argo CD** for everything inside the
cluster.

## Terraform (`infra/terraform`)

Applied to floci by `task tf:apply`; `task tf:plan` shows drift.

| Module | Creates |
|---|---|
| `modules/eks-cluster` | the EKS cluster `shop`, its node group and their IAM roles |
| `modules/event-bus` | an EventBridge bus, and per subscription: rule → SQS queue + DLQ + queue policy |
| `modules/environment` | one environment: its bus and subscriptions, DynamoDB tables, seed stock |
| `local/` | the root: provider pointed at floci, ECR repositories, the cluster, environments `dev` and `prod` |

| Resource | Names |
|---|---|
| ECR repositories (immutable tags) | `shop/orders`, `shop/inventory`, `shop/payments`, `shop/cuj`, `shop/docs` |
| EventBridge buses | `shop-dev`, `shop-prod` |
| SQS queues | `shop-<env>-{payments-order-events, orders-payment-events, inventory-order-events}` and `-dlq` |
| DynamoDB tables | `shop-<env>-{orders, payments, inventory-stock, inventory-reservations}` |

Adding an environment is one more `module "environment"` block plus a kustomize overlay.

## The cluster

floci's EKS starts a real single-node Kubernetes (k3s) in a container. Images are pulled
through floci's ECR mirror using the same `…dkr.ecr.us-east-1.amazonaws.com/shop/…` names they
would have on AWS.

| Namespace | Contents | Managed by |
|---|---|---|
| `argocd` | Argo CD | Helm (`task argocd:install`), then itself |
| `traefik` | ingress controller, port 8088 | Argo CD ← Helm chart |
| `dex` | OIDC identity provider | ″ |
| `gitea` | Git server and Actions | ″ |
| `observability` | Prometheus, Alertmanager, Grafana, Loki, Tempo, Pyroscope, OTel Collector, SLO rules, dashboards | ″ + `infra/k8s/observability` |
| `docs` | this site | Argo CD ← `infra/k8s/docs` |
| `shop-dev`, `shop-prod` | the services | Argo CD ← `infra/k8s/apps/overlays/*` |

Chart versions are pinned in `infra/k8s/gitops/platform/*.yaml`, with their values inline.

## Networking

- **From your machine:** `http://<name>.localhost:8088` → a loopback-only port → Traefik →
  the Ingress for `<name>`. Names: `argocd`, `gitea`, `grafana`, `prometheus`,
  `alertmanager`, `dex`, `docs`.
- **Inside the cluster** the same names resolve to Traefik (a CoreDNS rewrite in
  `infra/k8s/bootstrap`), so OIDC issuer URLs are identical for browsers and pods.
- **Pods → AWS:** `http://localhost.floci.io:4566`, injected by the `floci` kustomize
  component together with static test credentials.

## Storage

| Component | Volume | Retention |
|---|---|---|
| Prometheus | 5 Gi | 30 days — SLOs are measured over 28 |
| Loki | 10 Gi | 72 h |
| Gitea | 2 Gi | — |
| Tempo, Pyroscope | none (lost on restart) | 72 h |

## Security posture of the workloads

Non-root, read-only root filesystem, all capabilities dropped, no service-account token
mounted unless needed, CPU requests and memory limits on everything. Two Argo CD projects limit
blast radius: `platform` may touch the cluster; `shop` may only deploy namespaced workloads
into `shop-dev` / `shop-prod` from this repository.
