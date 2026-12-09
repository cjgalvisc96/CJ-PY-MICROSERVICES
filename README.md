# shop — event-driven microservices on a local EKS, fully observable, deployed by GitOps

A realistic order-fulfilment system you can run on a laptop: three Python services talking
**gRPC** and **EventBridge**, on an **EKS** cluster emulated by [floci](https://floci.io), deployed
**pull-based** by **Argo CD** from **Gitea**, and observed with **OpenTelemetry** end to end —
metrics in Prometheus, logs in Loki, traces in Tempo, profiles in Pyroscope — with SLOs, error
budgets and burn-rate alerts on top.

```
task up          # ~10 min: emulator -> Terraform -> Argo CD -> platform -> first release
task urls        # where everything is
```

![Argo CD applications](docs/screenshots/argocd-applications.png)

## What is in the box

| Concern | How |
|---|---|
| Domain | `orders` → `inventory` (sync gRPC) → `payments` (async, EventBridge → SQS) → back to `orders`: a saga with compensation |
| Code | Python 3.14, uv workspace, DDD layers enforced by import-linter, coverage ≥ 97 % |
| Correlation | one **transaction id** per business operation, on every span, log line and event |
| Metrics | the four golden signals only — 7 low-cardinality metrics, **native histograms** |
| Logs / traces / profiles | Loki / Tempo / Pyroscope, all through one OpenTelemetry Collector |
| Reliability | SLI → SLO (per-env targets) → SLA, multi-window burn-rate alerts, CUJ prober + release gate |
| Infra | Terraform → floci (EKS, ECR, EventBridge, SQS, DynamoDB) |
| Delivery | Gitea Actions builds and commits a tag; Argo CD pulls it. Kustomize overlays `dev` / `prod` |
| Access | single sign-on (Dex) for Argo CD, Grafana and Gitea |

## Documentation

A MkDocs site: `task docs:serve` locally, or <http://docs.localhost:8088> in the running lab.

- [Getting started](docs/getting-started.md) — prerequisites, `task up`, a guided tour
- [Architecture](docs/architecture.md) — services, the saga, DDD layout, the event contract
- [Observability](docs/observability.md) — golden signals, transaction id, SLI/SLO/SLA/CUJ, alerts
- [Delivery](docs/delivery.md) — GitOps flow, environments, CI/CD, promotion, SSO
- [Reference](docs/reference/api.md) — gRPC API, events, configuration, infrastructure, tasks
- [Development](docs/development/workflow.md) — workflow, testing, the agent harness
- [Runbooks](docs/operations/runbooks.md) and [troubleshooting](docs/operations/troubleshooting.md)
- [Decisions](docs/adr/README.md) — why it is built this way

## Everyday commands

| | |
|---|---|
| `task check:all` | lint, types, dead code, tests + coverage, architecture, manifests, docs |
| `task test:cuj` | run the critical user journeys against `ENV=dev` (default) or `prod` |
| `task release` | build + push images, pin them in the dev overlay, push — Argo CD deploys |
| `task promote` | move dev's exact images to prod, gated on the journeys |
| `task chaos:inventory-down` / `-up` | game day: watch an SLO burn and alerts fire |
| `task status` / `task logs SVC=orders` | what is running |
| `task down` | delete the lab |

> **Lab only.** Passwords, OIDC client secrets and the runner token are plain text in Git so the
> lab is reproducible with one command. Nothing here is a production secret-management pattern.
