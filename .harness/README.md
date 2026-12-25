# Agent Harness

Everything an AI coding agent needs to work on this project, whichever model or tool drives it:

```
.harness/
├── rules/      # always-on constraints: architecture, coding style, testing, operations
├── skills/     # step-by-step procedures, loaded when needed: add a service, a use case
├── agents/     # specialists to delegate to: architect (reviews), tester (writes tests)
├── commands/   # runnable workflows: the quality gate
└── hooks/      # scripts a tool runs by itself: lint and format each edited Python file
```

`AGENTS.md` at the project root is the entry point most tools read. `CLAUDE.md` and
`.claude/{rules,skills,agents,commands}` are symlinks to these files, so there is one copy of
everything. Only `.claude/settings.json` is specific to one tool: it connects the hook, allows the
quality-gate tasks and denies reading `.env`.

## What enforces what

Guidance can be forgotten, so whatever can be checked is checked:

| Rule | Enforced by |
|------|-------------|
| Layers, service independence, framework-free domain | `task check:architecture` |
| Style, types, dead code | the edit hook, `task check:linter`, `task check:types`, `task check:deadcode` |
| Insecure Python code | `task check:sast` |
| Tests and 97 % coverage | `task test:coverage` |
| Stubs match `proto/`; manifests render | `task proto:check`, `task check:manifests` |
| Known vulnerabilities, committed secrets, misconfiguration | `task check:security`, `task check:image` |
| This harness: every task, link and skill it names exists | `tests/architecture/test_harness.py` |

## Keeping it useful

- Add a rule when an agent repeats a mistake, and prefer a check over a sentence.
- Add a skill for a procedure done more than twice, and an agent only for work that gains from a
  fresh context, such as a review.
- Delete what no longer earns its place: every rule is read in every session.
