# Getting started

## Prerequisites

Docker, [Task](https://taskfile.dev), [uv](https://docs.astral.sh/uv/), Terraform ≥ 1.9, kubectl,
Helm, kustomize and the AWS CLI. About 8 CPUs / 16 GB free for the cluster.

Nothing needs `sudo` or `/etc/hosts`: every UI is served at `http://<name>.localhost:8088`, and
`*.localhost` already resolves to your machine.

## Bring it up

```bash
cp .env.example .env     # only if port 4566 is taken: set FLOCI_PORT
task up
```

`task up` runs these steps, each of which is also a task you can run alone:

| Step | Task | What happens |
|---|---|---|
| 1 | `floci:up` | starts floci (local AWS) and a loopback port for the ingress |
| 2 | `tf:apply` | Terraform creates the EKS cluster, ECR repos, and per environment: an EventBridge bus, rules, SQS queues + DLQs, DynamoDB tables |
| 3 | `eks:kubeconfig` | writes `.kube/config` |
| 4 | `argocd:install` | the **only** Helm install done by hand |
| 5 | `gitops:bootstrap` | applies the app-of-apps; Argo CD installs Traefik, Dex, Gitea, Prometheus, Loki, Tempo, Pyroscope, the Collector |
| 6 | `gitea:ship` | pushes this repository to the in-cluster Gitea (Argo CD's source of truth) |
| 7 | `release` | builds four images, pushes them to ECR, pins the tag in the dev overlay — Argo CD deploys |

The first release only pins **dev**. Run `task promote` to roll prod.

!!! note
    Argo CD deploys what is **committed**. `gitea:ship` pushes `HEAD`; uncommitted changes stay
    on your laptop.

## Sign in

One identity for everything (Dex): **`admin@shop.local` / `shop-admin`**.

| | URL |
|---|---|
| Argo CD | <http://argocd.localhost:8088> → *Log in via Dex* |
| Grafana | <http://grafana.localhost:8088> → *Sign in with Dex* |
| Gitea | <http://gitea.localhost:8088> → *Sign in with dex* |
| Prometheus / Alertmanager | <http://prometheus.localhost:8088> / <http://alertmanager.localhost:8088> |

![Dex login](screenshots/sso-dex-login.png)

## A ten-minute tour

1. **Place an order.** `task test:cuj` runs both critical user journeys and prints a
   transaction id for each.
2. **Follow it.** In Grafana → Explore → Tempo, search
   `{ span.transaction.id = "<id>" }`. One trace spans `orders`, `inventory` and `payments`,
   across gRPC *and* the event bus. Switch to Loki and filter `transaction_id="<id>"` for the
   same story in logs. See [Observability](observability.md).
3. **Look at the signals.** Dashboards *Golden signals* and *SLOs and error budgets*.
4. **Break it.** `task chaos:inventory-down`, then watch the dev SLO dashboard and
   Alertmanager. `task chaos:inventory-up` ends it. The [runbook](operations/runbooks.md#slo-burn)
   walks through the diagnosis.
5. **Ship a change.** Edit code, commit, `task release`. Watch Argo CD roll dev; `task promote`
   moves the same images to prod. See [Delivery](delivery.md).

## Develop

```bash
task env:create      # uv sync
task check:all       # everything CI runs
task test:unit -- -k place_order
task test:all
task proto:gen       # after editing proto/
```

Tests need no Docker and no network: AWS and gRPC peers are replaced by in-memory fakes.

## Tear down

`task down` removes the cluster, the emulator and the Terraform state. floci keeps its state in
memory, so a restart of the floci container also means starting again from `task up`.
