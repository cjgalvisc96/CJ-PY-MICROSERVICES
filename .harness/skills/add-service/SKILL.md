---
name: add-service
description: >-
  Add a new deployable service to the workspace: package, layers, contracts, image, cloud
  resources, Kubernetes manifests, architecture contracts and SLO — every place it touches.
---

# Skill: Add a Service

A service is a bounded context with its own data and its own deployment. Add one only when a
capability needs to be owned, scaled or released separately (ask the `architect` agent if in doubt) — otherwise use
`add-use-case`. Copy the shape of `services/payments` (event-driven worker) or `services/orders`
(gRPC API + consumer). `<svc>` below is the new name.

## Checklist — every place a service touches

### Code

1. **Workspace member** — `services/<svc>/pyproject.toml` (deps: `shopkit`, `contracts` as
   workspace sources; script `<svc>-service = "<svc>.main:main"`), `services/<svc>/__init__.py`,
   `src/<svc>/{domain,application,infrastructure,presentation}/`, `container.py` (with `build_container`), `config.py`
   (`Settings(ServiceSettings)`, `service_name = "<svc>"`, `event_source = "shop.<svc>"`),
   `main.py` (`bootstrap` → `build_container` → `serve`). `members = ["services/*"]` picks it up; run
   `uv sync`.
2. **Root `pyproject.toml`**
   - `[tool.ruff.lint.isort] known-first-party` — add `<svc>`.
   - `[tool.importlinter] root_packages` — add `<svc>`.
   - A new `"<svc> layering"` layers contract.
   - Add `<svc>` to "Services are independent", `<svc>.domain` to "Domain layers are
     framework-free", `<svc>.application` to "Application layers do not know transports or AWS" and `<svc>` to the forbidden modules of
     "Shared kernel does not import services". `tests/architecture` fails if you forget one of
     the first three.
3. **Contracts** — if it serves gRPC: `proto/shop/<svc>/v1/<svc>.proto`, then `task proto:gen`
   (and the `__init__.py` files under `libs/contracts/src/shop/<svc>/v1/`). Events it publishes
   are `DomainEvent`s; their class name is the `detail-type`.
4. **Tests** — `services/<svc>/tests/{unit,integration,support}/`, each with an `__init__.py`, as in
   `services/orders/tests`; coverage stays >= 97%.

### Image

5. **Dockerfile** — nothing to edit: it is parameterised (`--build-arg SERVICE=<svc>`).
6. **`Taskfile.yml`** — add `<svc>` to `IMAGES` so `release` builds, pushes and pins it.
7. **CI** — nothing to change: `.gitea/workflows/ci-cd.yml` calls `task release`, which iterates
   `IMAGES` from the Taskfile.

### Cloud resources (`infra/terraform`)

8. **ECR** — add `<svc>` to the `images` variable in `infra/terraform/local` (→ `shop/<svc>`).
9. **Tables** — add `<svc>[-<thing>] = "<hash key>"` to `local.tables` in
   `modules/environment/main.tf`. One owner per table.
10. **Queues** — for each event it consumes, add a subscription
    `<svc>-<source>-events = { sources = ["shop.<publisher>"], detail_types = [...] }` in the
    same file (creates rule, queue, DLQ). The name must equal the `consumer_queue` suffix in
    `config.py`.
11. `task tf:plan`, then `task tf:apply`.

### Kubernetes (`infra/k8s/apps`)

12. **Base** — `base/<svc>.yaml` (ServiceAccount, Deployment using image `shop/<svc>`, `envFrom`
    the `shop-env` ConfigMap, gRPC probes, resource requests/limits, read-only root filesystem;
    a headless Service if it serves gRPC) and list it in `base/kustomization.yaml`.
13. **Overlays** — add a `shop/<svc>` entry to `images:` in `overlays/dev` and `overlays/prod`
    (`task release` / `task promote` maintain the tags afterwards); replicas in prod.
14. Callers get its address by env var (e.g. `INVENTORY_TARGET=dns:///<svc>:50051`), set in base.

### Reliability

15. **Signals** — none to add; `shopkit` emits them under `job="shop/<svc>"`.
16. **SLO** — if it is user-facing or on a critical journey: SLI rules in
    `infra/k8s/observability/rules/slo.yaml`, targets (`slo:objective:ratio`, `slo:sla:ratio`) in
    both `overlays/<env>/slo-objectives.yaml`, and a line in `docs/operations/runbooks.md`.
17. **Journey** — extend or add a CUJ in `tools/cuj/src/cuj/journeys.py` if customers can see it.
18. **Docs** — the service table and the event flow in `docs/`.

## Verify

```bash
task check:all            # quality + architecture + manifests + docs
task check:image          # the new image has no known vulnerabilities
task release              # ships through Gitea -> Argo CD
task status               # shop-dev Synced / Healthy, pod Running
task test:cuj ENV=dev
task promote
```

Never `kubectl apply` the new manifests to get it running: if Argo CD does not deploy it, the
manifests in Git are wrong.
