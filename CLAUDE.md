# shop — gRPC + EventBridge microservices (DDD), GitOps on a local EKS

Three Python 3.14 services (`orders`, `inventory`, `payments`) in a uv workspace. `orders` calls
`inventory` over gRPC, then the order is settled asynchronously through EventBridge → SQS
(`OrderPlaced` → `PaymentAuthorized | PaymentDeclined` → `OrderConfirmed | OrderRejected`).
Everything is observable (OpenTelemetry → Prometheus, Loki, Tempo, Pyroscope) and deployed
pull-based: Git (Gitea) is the deploy API, Argo CD does the deploying.

## Layout

| Path | What |
|------|------|
| `proto/` → `libs/contracts/` | gRPC contracts and their generated stubs (package `shop`) |
| `libs/shopkit/` | Shared kernel: domain base classes, gRPC server/client, EventBridge/SQS, telemetry |
| `services/<svc>/src/<svc>/` | `domain/ application/ infrastructure/ presentation/` + `container.py`, `config.py`, `main.py` |
| `tools/cuj/` | Critical user journeys: `cuj-check` (release gate) and `cuj-prober` (feeds the CUJ SLO) |
| `infra/terraform/` | AWS resources (EKS, ECR, EventBridge + SQS, DynamoDB) against floci |
| `infra/k8s/` | `bootstrap/`, `gitops/` (app-of-apps), `apps/` (base + `dev`/`prod` overlays), `observability/` |

## Commands

```bash
task env:create          # uv sync
task check:all           # everything CI runs: quality + architecture + manifests
task check:quality       # ruff, pyright, vulture, tests with coverage >= 97%
task check:architecture  # import-linter contracts
task test:unit -- -k name
task proto:gen           # after editing proto/
task up | down | status  # the local lab (floci EKS + Argo CD + platform)
task release             # build, push, pin dev overlay, push to Gitea -> Argo CD deploys
task test:cuj ENV=dev    # release gate, runs in-cluster
task promote             # dev's exact tags -> prod, behind the CUJ gate
```

## Before changing anything, read

- `.claude/rules/architecture.md` — layering, service independence, telemetry and delivery rules
- `.claude/rules/coding-style.md` and `.claude/rules/testing.md`
- `.claude/skills/` — `add-use-case`, `add-service`
- `.agents/README.md` — the role charters (lead, developer, architect, tester, devops, sre)

## Never

- Import one service from another, or loosen an import-linter contract to get green.
- Put an id (transaction, order, trace, customer) in a metric label.
- `kubectl apply/edit/scale` in `shop-dev` / `shop-prod`: change Git and let Argo CD sync.
- Rebuild an image tag: tags are immutable, a new build is a new tag.
- Commit or push to a real remote unless asked.
