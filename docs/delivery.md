# Delivery

## Pull-based, in one picture

Nobody — no person, no pipeline — runs `kubectl apply` against `shop-dev` or `shop-prod`. The
pipeline's last step is a **Git commit**; Argo CD, running inside the cluster, notices and
pulls.

```mermaid
flowchart LR
  dev([developer]) -- git push --> gitea[(Gitea\nmain)]
  gitea -- trigger --> ci[Gitea Actions\nquality gate → build]
  ci -- push images --> ecr[(ECR)]
  ci -- "commit: pin tag in overlays/dev" --> gitea
  argocd[Argo CD] -- poll every 30s --> gitea
  argocd -- apply --> k8s[shop-dev / shop-prod]
  k8s -- pull images --> ecr
```

Why it matters: the cluster's credentials never leave the cluster, Git history **is** the
deployment history (`git revert` is a rollback), and drift is corrected automatically — a
manual `kubectl scale` is undone within seconds.

![Deploy commits in Gitea](screenshots/gitea-deploy-commits.png)

## Everything is an Argo CD Application

`task up` installs Argo CD with Helm and applies `infra/k8s/gitops` once. From then on Argo CD
manages itself and everything else (app-of-apps):

| Application | Source |
|---|---|
| `root` | `infra/k8s/gitops` — the list of Applications below |
| `traefik`, `dex`, `gitea`, `kube-prometheus-stack`, `loki`, `tempo`, `pyroscope`, `otel-collector` | upstream Helm charts, version-pinned, values inline |
| `observability-config` | `infra/k8s/observability` — SLO rules, alerts, dashboards |
| `shop-dev`, `shop-prod` | `infra/k8s/apps/overlays/{dev,prod}` |

![The prod application in Argo CD](screenshots/argocd-shop-app.png)

To change the platform — a chart version, a Grafana setting, an alert threshold — edit the
YAML and push. There is no second way.

## Environments with Kustomize

```
infra/k8s/apps/
  base/                  Deployments, Services, ServiceAccounts, shared config
  components/floci/      the only emulator-specific bits (endpoint + static test credentials)
  overlays/dev/          namespace shop-dev, 1 replica, dev SLO targets, image tags
  overlays/prod/         namespace shop-prod, 2 replicas, prod SLO targets, image tags
```

An overlay holds only what **differs**: namespace, resource prefix (`shop-dev` / `shop-prod`
selects the bus, queues and tables), replicas, SLO targets and the image tags. On real AWS you
would drop the `floci` component and use EKS Pod Identity; nothing else changes.

## CI/CD

`.gitea/workflows/ci-cd.yml` runs on every push to `main`:

1. one job per gate, so one failure never hides another: lint, types, dead code, insecure code,
   architecture, tests with coverage ≥ 97 %, generated stubs up to date, manifests render, and
   trivy on the dependencies, the files and every service image
2. if all of them pass, build one image per deployable, tagged with the commit SHA; push to ECR (tags are immutable)
3. `kustomize edit set image` in `overlays/dev`, commit `deploy: <sha> to dev [skip ci]`, push

Each step is a `task`, so the pipeline and your shell run the same thing: `task release` is the
pipeline's last two steps. Start the runner with `task ci:runner`.

![Pipeline runs](screenshots/gitea-actions.png)

## The documentation is delivered the same way

`.gitea/workflows/docs.yml` runs when `docs/` or `mkdocs.yml` change: a strict MkDocs build
(a broken link fails it), an nginx image with the rendered site, and a commit that pins the tag
in `infra/k8s/docs`. Argo CD serves it at <http://docs.localhost:8088>. Locally:
`task docs:serve` to preview, `task docs:release` to publish.

![The documentation site](screenshots/docs-site.png)

## Promotion

Prod receives **the images that ran in dev**, never a rebuild.

```bash
task promote              # gate: run the critical user journeys against dev
task promote GATE=slo     # gate: dev's checkout SLO had traffic and burned < 1x in the last 30 min
```

Either gate, then the dev tags are copied into `overlays/prod` and committed. The *Promote to
prod* workflow (manual trigger in Gitea) uses the SLO gate, because CI has no access to the
cluster — only to Prometheus.

Rollback: `git revert` the deploy commit and push.

## Single sign-on

Dex is the identity provider for Argo CD, Grafana and Gitea (OIDC). The lab has one static
user; in a real setup Dex would federate to your company directory and nothing downstream
would change.

| App | Mapping |
|---|---|
| Argo CD | `admin@shop.local` → `role:admin` (RBAC in the chart values) |
| Grafana | `admin@shop.local` → Admin, anyone else → Viewer; the local `admin` account is break-glass |
| Gitea | account auto-created on first login; the `gitops` account is for automation |

## From lab to real AWS

| Lab | Real |
|---|---|
| floci endpoints in the Terraform provider | remove the endpoint overrides; add a remote state backend |
| static test credentials (`components/floci`) | EKS Pod Identity / IRSA per ServiceAccount |
| plain-text secrets in Git | External Secrets + AWS Secrets Manager, or SOPS |
| Gitea + Dex in the cluster | your Git host and identity provider |
| public EKS API endpoint, Kubernetes secrets not encrypted with KMS (accepted in `.trivyignore.yaml`) | private endpoint or an allow-list of CIDRs, `encryption_config` with a KMS key |
| one node, both environments | one cluster (or account) per environment |
| single-binary Loki / Tempo / Pyroscope on local disk | object storage, or the managed equivalents |
