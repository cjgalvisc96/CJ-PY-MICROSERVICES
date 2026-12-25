# Development workflow

## Set up

```bash
task env:create
task check:all
```

Python 3.14 and all tools are managed by uv from `pyproject.toml` and `uv.lock`. The
repository is one uv **workspace**: `libs/*`, `services/*` and `tools/*` are separate packages
installed together in editable mode.

## The loop

1. Change code and its tests.
2. `task test:unit -- -k <name>` while iterating; `task check:all` before committing.
3. Commit, then `task release` (or push to Gitea and let the pipeline do it).
4. Watch Argo CD roll dev; `task test:cuj`; `task promote`.

## Where does this change go?

| I want to… | Touch |
|---|---|
| change a business rule | the aggregate in `services/<svc>/src/<svc>/domain/` and its test |
| add an operation | a use case in `application/`, wired in `container.py`, exposed in `presentation/` |
| talk to something new (a table, an API) | a **port** in `application/ports.py` or `domain/repositories.py`, an adapter in `infrastructure/`, a fake in `tests/support/fakes.py` |
| change a gRPC contract | `proto/…`, then `task proto:gen`; additive changes only |
| publish or consume an event | see [Events → Adding an event](../reference/events.md#adding-an-event) |
| change behaviour common to all services | `libs/shopkit` — keep it free of business logic |
| add an AWS resource | `infra/terraform/modules/environment` (so both environments get it) |
| change replicas, limits, env vars | `infra/k8s/apps/base` or an overlay |
| change an SLO target | `infra/k8s/apps/overlays/<env>/slo-objectives.yaml` |
| add a metric | first ask whether it feeds an SLO or a saturation alert; if not, make it a span attribute or log field |

## Rules the build enforces

| Rule | Enforced by |
|---|---|
| format and lint | ruff |
| types | pyright (standard mode, whole workspace) |
| no dead code | vulture |
| no insecure Python code | bandit |
| no known vulnerabilities, committed secrets or misconfiguration | trivy: `task check:security`, `task check:image` |
| layers point inwards; services do not import each other; domain has no frameworks; application has no gRPC/boto3 | import-linter (seven contracts) and `tests/architecture` |
| ≥ 97 % coverage | pytest-cov |
| generated stubs match `proto/` | `task proto:check` |
| manifests render, Terraform validates, docs build | `task check:manifests`, `task docs:build` |

## Conventions

- **Use cases** are classes with one `execute` method and constructor-injected ports. They take
  and return DTOs, never protobuf messages or DynamoDB items.
- **Aggregates** protect their invariants and record domain events; nothing outside mutates
  their state.
- **Errors**: raise a `DomainError` subclass; the gRPC interceptor maps it to a status. Do not
  build statuses in servicers.
- **Blocking I/O** (boto3) runs in a thread (`asyncio.to_thread`) inside the adapter; the
  application layer is all `async`.
- **Logging**: `logger.info("order.placed", extra={...})` — an event name plus fields, never
  an interpolated sentence. Trace and transaction ids are added automatically.
- **No secrets in code or images**; configuration comes from the environment
  ([Configuration](../reference/configuration.md)).

## Dependencies

`uv.lock` pins every package, and CI refuses a lock that does not match `pyproject.toml`. Image,
chart and tool versions are pinned where they are used. `renovate.json` proposes the updates, once
the [Renovate](https://docs.renovatebot.com/) app is enabled for the repository.

A trivy finding is fixed by upgrading. One that has to stay is accepted in `.trivyignore.yaml`,
limited to its file and with the reason.

## Adding a service

The `add-service` skill (`.harness/skills/add-service/SKILL.md`) lists every place a new
deployable touches. In short: workspace package with the four layers; proto and stubs if it has
an API; `IMAGES` in the Taskfile; ECR repository, queues and tables in Terraform; a base
manifest and an image entry in both overlays; the import-linter contracts; an SLO if users
depend on it.
