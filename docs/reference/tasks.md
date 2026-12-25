# Task reference

Everything is a [Task](https://taskfile.dev) target; CI calls the same targets. `task` alone
lists them.

## Develop

| Task | Does |
|---|---|
| `env:create` | `uv sync` — virtualenv with every workspace member |
| `check:linter` / `fix:linter` | ruff lint + format check / auto-fix |
| `check:types` | pyright |
| `check:deadcode` | vulture |
| `check:sast` | bandit: insecure Python code |
| `check:security` | trivy: vulnerable dependencies, committed secrets, misconfiguration (needs Docker) |
| `check:image` | build every service image and scan it with trivy (needs Docker) |
| `check:architecture` | import-linter (layering, service independence) and `tests/architecture` |
| `test:unit -- <pytest args>` | the unit tests |
| `test:integration -- <pytest args>` | adapters, in-process gRPC, wiring, journeys (no Docker, no network) |
| `test:all -- <pytest args>` | the whole suite |
| `test:coverage` | the suite with the ≥ 97 % gate |
| `check:quality` | linter + types + dead code + insecure code + coverage |
| `check:kustomize` / `check:terraform` / `check:manifests` | render every kustomization / validate Terraform / both |
| `check:all` | quality + architecture + manifests + docs build — **run before pushing** |
| `clean:cache` | remove the virtualenv and tool caches |
| `proto:gen` / `proto:check` | regenerate stubs / fail if they are stale |

## Lab lifecycle

| Task | Does |
|---|---|
| `up` | the whole lab, from nothing |
| `down` | delete it (asks first) |
| `floci:up` · `tf:apply` · `tf:plan` · `eks:kubeconfig` · `argocd:install` · `gitops:bootstrap` · `platform:wait` | the individual steps of `up` |
| `urls` | where every UI is, and the login |
| `status` | Argo CD applications and pods |
| `logs SVC=orders ENV=dev` | tail a service |

## Deliver

| Task | Does |
|---|---|
| `gitea:ship` | push `HEAD` to the lab's Gitea (force: this is how the lab takes your history) |
| `images:build` / `images:push` | one image per deployable, tagged `TAG` (default: commit SHA) |
| `release` | build, push, pin the tag in `overlays/dev`, commit, push — Argo CD deploys |
| `promote` | copy dev's tags to `overlays/prod` behind a gate (`GATE=cuj` default, or `GATE=slo`) |
| `test:cuj ENV=dev` | run the critical user journeys inside that environment |
| `gate:slo` | the SLO gate alone: dev's checkout journey healthy for 30 min |
| `ci:runner` | start the Gitea Actions runner |

## Operate and document

| Task | Does |
|---|---|
| `chaos:inventory-down` / `chaos:inventory-up` | game day: partition inventory, then heal |
| `docs:serve` | live-reload this site at <http://localhost:8765> (`DOCS_PORT` to change it; if the port is taken, the next free one is used and printed) |
| `docs:build` | strict build into `.site/` |
| `docs:release` | build the docs image, push, pin, commit — published at <http://docs.localhost:8088> |
| `docs:screenshots -- <group>` | re-capture screenshots with Playwright (`argocd`, `gitea`, `grafana`, `alerting`, `docs`) |
