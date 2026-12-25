# Command: quality-gate

Run the full pre-merge gate. It mirrors CI and must pass before any change is merged or released.

## Run

```bash
task check:all
```

(`check:all` = `check:quality` + `check:architecture` + `check:manifests` + `docs:build`.) CI also
runs the last three rows of the table: run `task proto:check` when a `.proto` changed,
`task check:security` when a dependency or a file under `infra/` did, and `task check:image` when
the `Dockerfile` did.

## What each step checks

| Step | Checks |
|------|--------|
| `task check:linter` | `ruff check` and `ruff format --check` (line length 100) |
| `task check:types` | pyright |
| `task check:deadcode` | vulture |
| `task check:sast` | bandit: insecure Python code |
| `task test:coverage` | the whole suite, shuffled, with the coverage gate **>= 97%** |
| `task check:architecture` | import-linter: per-service layering, services are independent, framework-free domain, transport-free application, a kernel that imports no service; plus `tests/architecture` (service boundaries, this harness) |
| `task check:manifests` | every kustomization renders; `terraform fmt -check` and `validate` |
| `task docs:build` | the documentation site, with no broken link |
| `task proto:check` | generated stubs in `libs/contracts` match `proto/` |
| `task check:security` | trivy: vulnerable dependencies, committed secrets, misconfiguration |
| `task check:image` | trivy: vulnerabilities in every service image (needs Docker) |

The first five are `task check:quality`.

## Pass criteria

- ruff clean and formatted; pyright `0 errors`; vulture and bandit silent.
- All tests pass in random order; coverage >= 97%.
- All seven import-linter contracts kept.
- All kustomizations build; Terraform formatted and valid.

## If it fails

- **Lint** → `task fix:linter`, then fix what remains by hand. Do not add `noqa` to pass.
- **Types / dead code** → fix the code; do not relax pyright or vulture configuration.
- **Architecture contract** → it is a real boundary break. Move the code or add a port; never
  loosen a contract to pass.
- **Insecure code** → fix it. A false positive gets `# nosec <id>` with the reason on the line above.
- **Vulnerability or misconfiguration** → upgrade or fix. If neither is possible, accept it in
  `.trivyignore.yaml`, limited to its file and with the reason.
- **Coverage** → add the missing tests; do not lower the threshold or widen `omit`.
- **A test fails only sometimes** → it depends on order or shared state. Re-run with the printed
  `--randomly-seed` and fix the test's isolation.
- **Manifests** → fix the YAML/HCL; never work around it by applying to the cluster by hand.

## After the gate (for a release)

```bash
task release              # dev, through Git -> Argo CD
task test:cuj ENV=dev     # critical user journeys against the deployed build
task promote              # same tags to prod (re-runs the CUJ gate)
```

Do not merge or promote on a red gate.
