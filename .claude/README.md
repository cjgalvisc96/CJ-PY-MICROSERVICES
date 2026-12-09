# Claude Code Harness

This directory configures Claude Code for ongoing AI-assisted development of the shop
microservices. It encodes the hard rules, reusable procedures and commands so an agent can
contribute without re-deriving the architecture each session. `CLAUDE.md` at the repo root is the
entry point.

## Contents

```
.claude/
├── rules/
│   ├── architecture.md     # layering, service independence, contracts, telemetry, delivery
│   ├── coding-style.md     # ruff/typing/naming, errors, logging, SOLID/DRY/KISS/YAGNI
│   └── testing.md          # coverage >= 97%, fakes for ports, hermetic suite, CUJ gate
├── skills/
│   ├── add-service/SKILL.md    # every place a new deployable touches
│   └── add-use-case/SKILL.md   # command/query + wiring + gRPC or event exposure + tests
└── commands/
    └── quality-gate.md     # the full pre-merge gate (mirrors CI)
```

## How it is used

- **Rules** are always-on constraints. They mirror what `import-linter`, the quality gate and the
  GitOps flow enforce mechanically, plus the few things no tool can check.
- **Skills** are step-by-step procedures for recurring structural work, so new code looks like the
  existing services.
- **Commands** are runnable workflows. `quality-gate` is the pre-merge check.

## Relationship to the agent harness

The role-based team lives under `.agents/` (Lead, Developer, Architect, Tester, DevOps, SRE). The
rules and skills here are the concrete conventions those roles enforce: the Architect owns
`rules/architecture.md` and the import-linter contracts, the Developer follows the skills, the
Tester owns `rules/testing.md`, DevOps and SRE own the delivery and telemetry sections.

## Source of truth

The mechanical checks win: `pyproject.toml` (contracts, coverage), `Taskfile.yml` (commands) and
the manifests under `infra/`. If a file here disagrees with them, fix this file.
