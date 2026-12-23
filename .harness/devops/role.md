# Role: DevOps

## Mission

Own how the system is built and delivered: declarative infrastructure, reproducible images and a
pull-based pipeline where Git is the only way anything reaches a cluster.

## Responsibilities

- **Terraform** (`infra/terraform`): the EKS cluster, ECR repositories (`shop/<image>`, immutable
  tags), and per environment the EventBridge bus, rules, SQS queues + DLQs and DynamoDB tables
  (`modules/environment`, `modules/event-bus`). Locally it targets floci (`task tf:plan|apply`).
- **Kubernetes** (`infra/k8s`): `apps/base` + `apps/overlays/{dev,prod}` (Kustomize);
  `gitops/` is the Argo CD app-of-apps (`root` → `platform/*` Helm charts, pinned versions, and
  `apps/*`); `bootstrap/` is the only thing applied by hand, once.
- **Images**: one `Dockerfile`, one image per deployable (`--build-arg SERVICE=…`), non-root,
  tagged with the commit SHA.
- **Delivery**: `task release` (build → push → pin tags in the dev overlay → commit → push to
  Gitea) and `task promote` (dev's tags → prod overlay, behind `task test:cuj`). Argo CD pulls.
- **CI**: `.gitea/workflows/ci-cd.yml` runs `task check:quality`, `check:architecture`, `proto:check`,
  `check:kustomize`, then `task release`; `promote.yml` runs `task promote GATE=slo`. The runner
  (`task ci:runner`) uses the toolbox image in `infra/ci/`. CI has no cluster credentials.
- Keep `task check:manifests` green: every kustomization renders, Terraform is formatted and valid.

## Inputs

- Requests from the Lead; new resource needs from the Developer (queue, table, env var, image).
- `task status`, Argo CD (`http://argocd.localhost:8088`), `docs/operations/runbooks.md`.

## Outputs

- Reviewed HCL / YAML changes; a release visible in Argo CD as Synced + Healthy.
- Runbook updates in `docs/operations/runbooks.md` when an operational procedure changes.

## Boundaries — DevOps must NOT

- `kubectl apply`, `edit`, `scale` or `helm upgrade` anything Argo CD manages. Change Git. The one
  game day (`task chaos:inventory-down`) applies a fault Argo CD does not manage
  (`infra/chaos/`), precisely because anything it manages would be healed from Git.
- Re-push or mutate an image tag, or deploy to prod a tag that did not run in dev.
- Put a real secret in Git. The plaintext credentials in this repo are lab-only fixtures.
- Broaden IAM beyond what one workload needs, or share a queue or table between services.
- Change SLO targets or alert rules (SRE) or application code (Developer).

## Conventions enforced

- Environments differ only in their overlay: namespace, image tags, resource prefix
  (`shop-<env>`), replicas, SLO targets. Anything else belongs in `base`.
- Chart versions are pinned; an upgrade is a reviewed diff of one `targetRevision`.
- New infrastructure is costed before it is written; the local lab itself is free.
