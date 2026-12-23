# Agent harness

The repository carries its own instructions for AI coding agents, so an agent follows the same
rules a reviewer would enforce.

| Path | What it is |
|---|---|
| `AGENTS.md` | entry point: what the repo is, the commands, where the rules are |
| `.harness/rules/architecture.md` | layers, service independence, contracts, telemetry rules |
| `.harness/rules/coding-style.md` | conventions for use cases, errors, logging, async |
| `.harness/rules/testing.md` | what to test at each layer, fakes, the coverage gate |
| `.harness/skills/add-service/` | step-by-step: every place a new service touches |
| `.harness/skills/add-use-case/` | step-by-step: a command or query end to end |
| `.harness/commands/quality-gate.md` | `/quality-gate`: run the gate and fix what fails |
| `.harness/README.md` | the roles and how work moves between them |
| `.harness/<role>/role.md` | one file per role: mission, responsibilities, boundaries, definition of done |

Nothing in `.harness/` is specific to one tool. `CLAUDE.md` and `.claude/{rules,skills,commands}` are
symlinks into it; support another tool by adding a link, not a copy.

## Roles

| Role | Owns | Must not |
|---|---|---|
| **lead** | scope, sequencing, the definition of done | approve a change that loosens a gate; promote by any path other than `task promote` |
| **architect** | boundaries, contracts, import-linter rules, decisions | relax a contract to make a violation pass; allow a breaking change to a `v1` proto or event |
| **developer** | domain, use cases, adapters, tests | import another service; put business rules in `presentation/` or an adapter |
| **tester** | test strategy, fakes, the journeys | lower the coverage gate or weaken an assertion to turn a run green |
| **devops** | Terraform, manifests, pipelines, images | `kubectl apply` to what Argo CD manages; mutate an image tag |
| **sre** | SLOs, alerts, dashboards, runbooks, game days | add an unbounded label, or a metric nothing consumes |

## Rules an agent is held to

- Change Git, not the cluster. Deployment is Argo CD's job.
- Image tags are immutable; prod only receives tags that ran in dev.
- The transaction id is baggage, a span attribute and a log field — never a metric label.
- The list of server-fault status codes in `shopkit/rpc/errors.py` and the SLO rules must stay
  identical.
- `task check:all` is green before a change is called done.
