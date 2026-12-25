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
| `<package>/tests/` | `unit/`, `integration/`, `support/` (fakes); service boundaries in `tests/architecture/` |
| `tools/cuj/` | Critical user journeys: `cuj-check` (release gate) and `cuj-prober` (feeds the CUJ SLO) |
| `infra/terraform/` | AWS resources (EKS, ECR, EventBridge + SQS, DynamoDB) against floci |
| `infra/k8s/` | `bootstrap/`, `gitops/` (app-of-apps), `apps/` (base + `dev`/`prod` overlays), `observability/` |

## Commands

```bash
task env:create          # uv sync
task check:all           # before finishing any change: quality + architecture + manifests + docs
task check:quality       # ruff, pyright, vulture, bandit, tests with coverage >= 97%
task check:architecture  # import-linter contracts + tests/architecture
task check:security      # trivy: dependencies, secrets, misconfiguration (check:image: the images)
task test:unit -- -k name  # also test:integration, test:all
task proto:gen           # after editing proto/
task up | down | status  # the local lab (floci EKS + Argo CD + platform)
task release             # build, push, pin dev overlay, push to Gitea -> Argo CD deploys
task test:cuj ENV=dev    # release gate, runs in-cluster
task promote             # dev's exact tags -> prod, behind the CUJ gate
```

## Before changing anything, read

All guidance for agents lives in [`.harness/`](.harness/README.md) and applies to any model or
tool; `CLAUDE.md` and `.claude/` only link to it.

- [`.harness/README.md`](.harness/README.md) — what is in the harness and what enforces each rule
- Rules (always apply): [`architecture`](.harness/rules/architecture.md),
  [`coding style`](.harness/rules/coding-style.md), [`testing`](.harness/rules/testing.md),
  [`operations`](.harness/rules/operations.md)
- Procedures: [`add a use case`](.harness/skills/add-use-case/SKILL.md),
  [`add a service`](.harness/skills/add-service/SKILL.md)
- Specialists: [`architect`](.harness/agents/architect.md) reviews structural changes,
  [`tester`](.harness/agents/tester.md) finds and writes missing tests
- Before finishing any change: `task check:all`
  ([`quality gate`](.harness/commands/quality-gate.md))

## Never

- Import one service from another, or loosen an import-linter contract to get green.
- Put an id (transaction, order, trace, customer) in a metric label.
- `kubectl apply/edit/scale` in `shop-dev` / `shop-prod`: change Git and let Argo CD sync.
- Rebuild an image tag: tags are immutable, a new build is a new tag.
- Commit or push to a real remote unless asked.
