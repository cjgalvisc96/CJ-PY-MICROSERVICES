# Rule: Operations

What keeps the system safe to deliver and run. `docs/delivery.md`, `docs/observability.md` and
`docs/operations/` explain how to operate it.

## Delivery

- Pull-based only. Never `kubectl apply/edit/scale` or `helm upgrade` what Argo CD manages: change
  the manifests in Git, Argo CD syncs (and self-heals drift). The one exception is the game day
  (`task chaos:inventory-down`), which applies a fault Argo CD does not manage.
- Image tags are immutable (ECR enforces it). A new build is a new tag; prod receives only tags
  that ran in dev (`task promote`).
- Environment differences live only in `infra/k8s/apps/overlays/<env>`; the rest belongs in `base`.
- Cloud resources are Terraform (`infra/terraform`); cluster state is Kustomize/Helm via Argo CD.
- `Taskfile.yml` is the single entry point, and CI (`.gitea/workflows/`) runs the same targets. A
  new check is a task first. CI has no cluster credentials.

## Telemetry

- The transaction id (`x-transaction-id` → baggage `transaction.id`) is a span attribute and a log
  field. It is **never** a metric label; neither is any other id.
- The golden-signal instruments in `shopkit/observability/metrics.py` are the complete metric set.
  Attribute values must be enumerable at build time. No new metric without an SLO, alert or panel
  that consumes it.
- `SERVER_FAULT_CODES` (`shopkit/rpc/errors.py`) defines which gRPC statuses burn the error
  budget. It must stay mirrored in the status-code regex in
  `infra/k8s/observability/rules/slo.yaml`; change both in one commit.
- Services do not instrument themselves: the interceptors and consumer in `shopkit` do it.

## Reliability

- SLO targets are data in `infra/k8s/apps/overlays/<env>/slo-objectives.yaml`; the SLA is always
  looser than the SLO. Never loosen an objective to silence an alert.
- Page on symptoms (fast burn, SLA at risk), never on causes; slow burn is a ticket.
- Every alert's `runbook` annotation points to an anchor that exists in
  `docs/operations/runbooks.md`.

## Security

- Secrets stay out of the repository and the logs. The plain-text credentials committed here are
  lab fixtures: never add a real one, and never print the contents of `.env`.
- Images run as a non-root user, without development dependencies. Versions are pinned, and
  Renovate updates them.
- A finding of `task check:security` is fixed. If it cannot be, accept it in `.trivyignore.yaml`,
  limited to its file and with the reason.
