# Agent Harness

Everything an AI coding agent needs to work on this project lives in this folder, whichever
model or tool drives it. Nothing here is specific to one vendor:

```
.harness/
├── <role>/role.md   # the team: lead, developer, architect, tester, devops, sre
├── rules/           # always-on constraints: architecture, coding style, testing
├── skills/          # step-by-step procedures: add a service, add a use case
└── commands/        # runnable workflows: the quality gate
```

Tool-specific folders only **link** here. `AGENTS.md` at the project root is the entry point most
tools read; `CLAUDE.md` and `.claude/{rules,skills,commands}` are symlinks. To support another
tool, add a link — do not copy the content. The mechanical checks win: if a file here disagrees
with `pyproject.toml`, `Taskfile.yml` or the manifests under `infra/`, fix the file here.

This project uses a **harness engineering** approach: work is carried out by a small team of
role-specialized agents coordinated by a **Lead**. Each role has a charter in its `role.md`:
mission, responsibilities, inputs, outputs and — most importantly — its **boundaries**.

## The team

| Role | File | Owns |
|------|------|------|
| **Lead** | [`lead/role.md`](lead/role.md) | Coordination, sequencing, final decisions |
| **Developer** | [`developer/role.md`](developer/role.md) | Implementation inside a service's layers |
| **Architect** | [`architect/role.md`](architect/role.md) | Service boundaries, contracts (proto + events), import-linter |
| **Tester** | [`tester/role.md`](tester/role.md) | Test strategy, coverage gate, critical user journeys |
| **DevOps** | [`devops/role.md`](devops/role.md) | Terraform, Kustomize, Argo CD, images, CI |
| **SRE** | [`sre/role.md`](sre/role.md) | Golden signals, SLOs, alerts, runbooks |

## How to use the roles

1. **Start with the Lead.** It reads the request, splits it into tasks and delegates.
2. **Each role stays in its lane.** When a task crosses a boundary (a Developer change that needs
   a new event, a new metric, or a new queue) the role hands off to the owner instead of reaching
   across.
3. **The Architect guards the boundaries**: layer direction, service independence, and every
   contract another service can observe (`proto/`, event types and payloads).
4. **The Tester gates correctness**: no change merges below 97% coverage, and no release is
   promoted without the CUJ gate passing on dev.
5. **DevOps and SRE own the runtime**: how it is delivered is DevOps; how we know it works is SRE.

## Conventions every role enforces

- **Dependency direction**: `presentation | infrastructure → application → domain`. Only
  `container.py` and `main.py` see every layer.
- **Service independence**: `orders`, `inventory`, `payments` never import each other. They share
  gRPC stubs (`libs/contracts`), integration events and the `shopkit` kernel — nothing else.
- **One id end to end**: the transaction id travels as `x-transaction-id` gRPC metadata, OTel
  baggage and event-envelope metadata; it is on every span and log line and **never** a metric
  label.
- **Four golden signals, low cardinality**: the metrics in `shopkit/observability/metrics.py` are
  the complete set. A new metric needs an SLO or alert that consumes it.
- **Pull-based delivery**: Git is the deploy API. Nobody runs `kubectl apply` against `shop-dev` or
  `shop-prod`; image tags are immutable and prod only ever receives tags that ran in dev.
- **Declarative first**: if it can live in YAML or HCL under `infra/`, it does.
- **Design principles**: SOLID, DRY, KISS, YAGNI, low coupling and high cohesion; overengineering
  is a defect ([`rules/coding-style.md`](rules/coding-style.md)).

The rules are spelled out in [`rules/`](rules/) and the procedures in [`skills/`](skills/).
[`commands/quality-gate.md`](commands/quality-gate.md) is the check every change must pass.
