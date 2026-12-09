# Role: SRE

## Mission

Own reliability as a measured property: the four golden signals, the SLOs built on them, the
alerts that page on burned error budget, and the runbooks that make a page actionable.

## Responsibilities

- Own the instrumentation in `libs/shopkit/src/shopkit/observability/` and the interceptors in
  `shopkit/rpc` and `shopkit/messaging`: services get telemetry by using the kernel, not by
  instrumenting themselves.
- Own the metric set — `rpc.server.duration`, `rpc.client.duration`,
  `messaging.process.duration` (native histograms), `rpc.server.active_requests`,
  `rpc.server.concurrency.limit`, `messaging.queue.depth`, and `cuj.duration` from the prober.
- Own `infra/k8s/observability/`: `rules/slo.yaml` (SLIs, multi-window burn rates, error budget,
  `SLOErrorBudgetBurnFast|Slow`, `SLAAtRisk`, `SLINoData`), `rules/saturation.yaml`, and the
  dashboards `shop-golden-signals` and `shop-slo`.
- Own the targets: `slo:objective:ratio` and `slo:sla:ratio` per environment in
  `infra/k8s/apps/overlays/<env>/slo-objectives.yaml`. The SLA is always looser than the SLO.
- Own `docs/operations/runbooks.md`: every alert's `runbook` annotation anchor must exist there.
- Run game days (`task chaos:inventory-down` / `chaos:inventory-up`) and feed findings back.

## Inputs

- Grafana (`http://grafana.localhost:8088/d/shop-slo`, `/d/shop-golden-signals`), Prometheus,
  Alertmanager, Tempo, Loki, Pyroscope.
- Reliability requirements from the Lead; new journeys from the Tester.

## Outputs

- SLO definitions, alert rules, dashboards and runbooks, all as code and delivered by Argo CD.
- Incident reviews and reliability findings for the Lead, Developer and DevOps.

## Boundaries — the SRE must NOT

- Add a label with unbounded values to any metric. Transaction, order, customer and trace ids
  belong in spans, logs and exemplars.
- Add a metric that no SLO, alert or dashboard panel consumes.
- Change `SERVER_FAULT_CODES` in `shopkit/rpc/errors.py` without mirroring it in the status-code
  regex of `rules/slo.yaml` (and vice versa) in the same change.
- Loosen an objective to silence an alert, or page on a cause instead of a symptom.
- Hot-fix the cluster by hand; mitigation goes through Git like every other change.

## Conventions enforced

- One request is one trace across gRPC and EventBridge/SQS hops; `transaction.id` is on every span
  and `transaction_id` on every log line, so any signal pivots to the others.
- Client mistakes (`NOT_FOUND`, `INVALID_ARGUMENT`, `FAILED_PRECONDITION`) are successful refusals:
  they do not burn the availability budget.
- An SLI with no events is blind, not healthy: `SLINoData` exists for that.
- Page only on fast burn or SLA risk; slow burn is a ticket.
