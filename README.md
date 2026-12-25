# shop

**Event-driven microservices you can actually operate — on a laptop.**

Three Python services talk **gRPC** and **EventBridge**, run on an **EKS** cluster emulated by
[floci](https://floci.io), are deployed **pull-based** by **Argo CD** from **Gitea**, and are
observed end to end with **OpenTelemetry**: metrics, logs, traces and profiles, with SLOs and
burn-rate alerts on top. One command brings all of it up.

```bash
task up      # ~10 min: emulator → Terraform → Argo CD → platform → first release
task urls    # where everything is
```

![Argo CD applications](docs/screenshots/argocd-applications.png)

## Contents

- [What it does](#what-it-does)
- [What you get](#what-you-get)
- [Quick start](#quick-start)
- [A five-minute tour](#a-five-minute-tour)
- [How a change reaches production](#how-a-change-reaches-production)
- [Repository layout](#repository-layout)
- [Everyday commands](#everyday-commands)
- [Documentation](#documentation)
- [Limits of the lab](#limits-of-the-lab)

## What it does

An order-fulfilment saga. Stock is reserved synchronously, because the customer is waiting;
payment is asynchronous, because card networks are slow; a declined payment releases the stock.

```mermaid
flowchart LR
  client([client / CUJ prober]) -- gRPC --> orders
  orders -- gRPC ReserveStock --> inventory
  orders -- OrderPlaced --> bus{{EventBridge → SQS}}
  bus --> payments
  payments -- PaymentAuthorized / Declined --> bus
  bus --> orders
  orders -- OrderRejected --> bus
  bus -- release stock --> inventory
```

Each service owns its DynamoDB tables and its queue. They share contracts (protobuf, event
payloads) and a small kernel library — never code or data.

## What you get

| Concern | How it is done here |
|---|---|
| **Code** | Python 3.14, uv workspace, DDD layers (`domain` / `application` / `infrastructure` / `presentation`) enforced by import-linter, coverage ≥ 97 % |
| **Sync + async** | gRPC with deadlines and load shedding; EventBridge → SQS with retries, dead-letter queues and idempotent handlers |
| **Correlation** | one **transaction id** per business operation on every span, log line and event |
| **Metrics** | the four golden signals and nothing else: 7 low-cardinality metrics, **native histograms** |
| **Logs · traces · profiles** | Loki · Tempo · Pyroscope, through one OpenTelemetry Collector, cross-linked in Grafana |
| **Reliability** | SLI → SLO (per-environment targets) → SLA, multi-window burn-rate alerts, runbooks |
| **User journeys** | CUJs as code: a prober feeding an SLO, and a release gate |
| **Infrastructure** | Terraform → floci: EKS, ECR, EventBridge, SQS, DynamoDB |
| **Delivery** | Gitea Actions builds and commits an image tag; Argo CD pulls it. Kustomize overlays `dev` / `prod` |
| **Security** | bandit on the code; trivy on dependencies, secrets, manifests and images; Renovate for updates |
| **Access** | single sign-on (Dex) for Argo CD, Grafana and Gitea |
| **Docs** | a MkDocs site, built in CI and published in the cluster |
| **AI agents** | vendor-neutral rules, skills and agents in `.harness/` (entry point: `AGENTS.md`) |

## Quick start

**Needs:** Docker, [Task](https://taskfile.dev), [uv](https://docs.astral.sh/uv/),
Terraform ≥ 1.9, kubectl, Helm, kustomize, the AWS CLI — and about 8 CPUs / 16 GB free.
No `sudo`, no `/etc/hosts`.

```bash
cp .env.example .env    # only if port 4566 is taken: set FLOCI_PORT
task up
```

Sign in everywhere with **`admin@shop.local` / `shop-admin`** (via Dex):

| | |
|---|---|
| Argo CD | <http://argocd.localhost:8088> |
| Grafana | <http://grafana.localhost:8088> — dashboards *Golden signals*, *SLOs and error budgets* |
| Gitea | <http://gitea.localhost:8088> |
| Prometheus · Alertmanager | <http://prometheus.localhost:8088> · <http://alertmanager.localhost:8088> |
| Documentation | <http://docs.localhost:8088> |

`task down` removes everything.

## A five-minute tour

**1. Place an order and follow it.** `task test:cuj` runs the critical user journeys and prints
a transaction id for each. Paste one into Grafana → Explore → Tempo as
`{ span.transaction.id = "<id>" }`: one trace, three services, across gRPC and the event bus.

![One checkout as a single trace](docs/screenshots/grafana-trace.png)

**2. Read the signals.** Traffic, errors, latency and saturation for every service; the dots
on the latency chart are exemplars that open the trace of that exact request.

![Golden signals](docs/screenshots/grafana-golden-signals.png)

**3. Break it.** `task chaos:inventory-down` partitions inventory in dev. The error budget
burns, the fast-burn alert pages within about ten minutes, and the
[runbook](docs/operations/runbooks.md#slo-burn) walks you from the alert to the failing hop.
`task chaos:inventory-up` heals it.

![An SLO burning during a game day](docs/screenshots/grafana-slo-dev.png)

## How a change reaches production

Nobody runs `kubectl apply`. The pipeline's last step is a Git commit; Argo CD pulls it.

```mermaid
flowchart LR
  dev([you]) -- git push --> gitea[(Gitea)]
  gitea --> ci[Gitea Actions<br/>gate → build]
  ci -- images --> ecr[(ECR)]
  ci -- "commit: pin tag (dev)" --> gitea
  argocd[Argo CD] -- pulls --> gitea
  argocd --> k8s[shop-dev → shop-prod]
```

```bash
git commit -am "…" && task release   # build, push, pin dev — Argo CD rolls it out
task promote                         # the same images to prod, if the journeys pass on dev
```

Rollback is `git revert` of the deploy commit.

## Repository layout

```
proto/                  gRPC contracts (source of truth)
libs/contracts/         generated stubs
libs/shopkit/           shared kernel: DDD building blocks, gRPC, messaging, telemetry
services/               orders · inventory · payments
tools/cuj/              critical user journeys: prober + release gate
infra/terraform/        AWS resources (applied to floci)
infra/k8s/gitops/       Argo CD applications: platform charts and the shop
infra/k8s/apps/         kustomize base + overlays/dev, overlays/prod
infra/k8s/observability/  SLO rules, alerts, dashboards
docs/                   the MkDocs site
.gitea/workflows/       CI/CD, promotion, docs
tests/architecture/     service boundaries, checked for whatever services exist
.harness/               rules, skills, agents and hooks for AI coding tools (AGENTS.md is the entry point)
```

## Everyday commands

| | |
|---|---|
| `task check:all` | lint, types, dead code, insecure code, tests + coverage, architecture, manifests, docs |
| `task check:security` · `task check:image` | scan dependencies, secrets and manifests · the service images |
| `task test:unit -- -k name` · `test:integration` · `test:all` | tests (no Docker, no network) |
| `task release` · `task promote` | ship to dev · promote to prod |
| `task test:cuj ENV=prod` | run the journeys in an environment |
| `task status` · `task logs SVC=orders` | what is running |
| `task docs:serve` · `task docs:release` | preview the docs · publish them |
| `task chaos:inventory-down` · `-up` | game day |

All of them: [task reference](docs/reference/tasks.md).

## Documentation

Browse it at <http://docs.localhost:8088> (running lab) or `task docs:serve`.

![The documentation site](docs/screenshots/docs-site.png)

| | |
|---|---|
| [Getting started](docs/getting-started.md) | prerequisites, `task up`, a guided tour |
| [Architecture](docs/architecture.md) · [Services](docs/services.md) | the saga, the DDD layout, each service |
| [Observability](docs/observability.md) | transaction id, golden signals, SLI / SLO / SLA / CUJ, alerts |
| [Delivery](docs/delivery.md) | GitOps, environments, CI/CD, promotion, SSO, lab → real AWS |
| Reference | [gRPC API](docs/reference/api.md) · [events](docs/reference/events.md) · [configuration](docs/reference/configuration.md) · [infrastructure](docs/reference/infrastructure.md) · [tasks](docs/reference/tasks.md) |
| Development | [workflow](docs/development/workflow.md) · [testing](docs/development/testing.md) · [agent harness](docs/development/agent-harness.md) |
| Operations | [runbooks](docs/operations/runbooks.md) · [troubleshooting](docs/operations/troubleshooting.md) |
| [Decisions](docs/adr/README.md) | the trade-offs, and what each one costs |

## Limits of the lab

- **Secrets are plain text in Git** (Dex clients, passwords, the runner token) so the lab is one
  command. Never do this elsewhere — see
  [lab → real AWS](docs/delivery.md#from-lab-to-real-aws).
- **IAM is not enforced.** Pods use static test credentials instead of EKS Pod Identity.
- **floci keeps state in memory.** If its container restarts, run `task down` and `task up`.
- **Emulator latency is not AWS latency.** The latency SLO is sized for a laptop and can burn
  while images are building.
