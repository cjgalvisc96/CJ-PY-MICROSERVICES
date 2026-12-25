# Agent harness

The repository carries its own instructions for AI coding agents, so an agent follows the same
rules a reviewer would enforce.

| Path | What it is |
|---|---|
| `AGENTS.md` | entry point: what the repo is, the commands, where the rules are |
| `.harness/README.md` | what is in the harness and what enforces each rule |
| `.harness/rules/architecture.md` | layers, service independence, contracts, events |
| `.harness/rules/coding-style.md` | conventions for use cases, errors, logging, async |
| `.harness/rules/testing.md` | what to test at each layer, fakes, the coverage gate |
| `.harness/rules/operations.md` | delivery, telemetry, SLOs, security |
| `.harness/skills/add-service/` | step-by-step: every place a new service touches |
| `.harness/skills/add-use-case/` | step-by-step: a command or query end to end |
| `.harness/agents/architect.md` | a specialist that reviews boundaries and contracts, and edits nothing |
| `.harness/agents/tester.md` | a specialist that finds and writes the tests a change is missing |
| `.harness/commands/quality-gate.md` | `/quality-gate`: run the gate and fix what fails |
| `.harness/hooks/lint_edit.py` | lints and formats each Python file an agent edits |

Nothing in `.harness/` is specific to one tool. `CLAUDE.md` and
`.claude/{rules,skills,agents,commands}` are symlinks into it; support another tool by adding a
link, not a copy. `.claude/settings.json` connects the hook, allows the quality-gate tasks without
asking and denies reading `.env`.

`tests/architecture/test_harness.py` fails when a document names a task, file or skill that does
not exist, so the instructions cannot drift from the project.

## Rules an agent is held to

- Change Git, not the cluster. Deployment is Argo CD's job.
- Image tags are immutable; prod only receives tags that ran in dev.
- The transaction id is baggage, a span attribute and a log field — never a metric label.
- The list of server-fault status codes in `shopkit/rpc/errors.py` and the SLO rules must stay
  identical.
- `task check:all` is green before a change is called done.
