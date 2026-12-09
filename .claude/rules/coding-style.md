# Rule: Coding Style

Enforced by `task check:linter` (ruff), `task check:types` (pyright) and `task check:deadcode`
(vulture). `task fix:linter` auto-fixes what it can. Do not relax their configuration to pass.

## Python

- Python 3.14, line length 100, formatted by `ruff format`.
- Full type hints on every function. `Any` only at untyped library seams (boto3 resources,
  `grpc.aio` contexts), never to dodge a real type error.
- No dead code: vulture runs on `libs/shopkit/src`, `services`, `tools`. Delete, don't comment out.
- `async` for all I/O. boto3 is synchronous: call it through `asyncio.to_thread` inside the
  adapter, never from a use case.

## Naming

- Use cases: `<Verb><Noun>Command` (writes) / `<Verb><Noun>Query` (reads), one public `execute`.
- Ports are `Protocol`s named for what the application needs (`OrderRepository`,
  `InventoryGateway`); adapters are named for the technology (`DynamoOrderRepository`,
  `GrpcInventoryGateway`).
- Domain events are past-tense facts (`OrderPlaced`, `PaymentDeclined`); that class name is the
  EventBridge `detail-type`.
- DTOs: `<Thing>Input` / `<Thing>Output`, with `from_entity` on outputs.
- Tests: `test_<behaviour_in_plain_words>`.

## Domain modelling

- Aggregates extend `shopkit.domain.AggregateRoot`, change state only through intention-revealing
  methods, and record events that the use case pulls and publishes.
- Value objects are frozen dataclasses that validate in `__post_init__`. Money is integer cents.
- Invalid input raises `DomainValidationError`; a missing aggregate `EntityNotFoundError`; an
  illegal transition `ConflictError`; a failing collaborator `DependencyError`.

## Errors

- Use cases raise domain errors only. The server interceptor maps them with
  `shopkit.rpc.errors.status_for`; do not call `context.abort` in a servicer for business errors.
- Adapters translate transport errors into `DependencyError` at the boundary.
- An event handler that raises is retried by SQS and lands in the DLQ: raise for transient
  failures, return for "already done".

## Logging

- `shopkit.observability.logging.get_logger(__name__)`; one JSON object per line on stdout.
- The message is a stable event name (`order.placed`); data goes in `extra={...}`.
- Never log secrets or payment tokens. `trace_id`, `span_id` and `transaction_id` are added for
  you — do not pass them by hand.

## Configuration

- Settings extend `shopkit.config.ServiceSettings` (pydantic-settings, environment variables).
  Resource names are derived with `self.resource("<suffix>")` from `resource_prefix`, never
  hard-coded per environment.

## Infrastructure as code

- YAML: two-space indent, a comment for every non-obvious value, chart versions pinned.
- HCL: `terraform fmt`; resources created with `for_each` over a map, not copy-pasted.
- Comments say *why*; the code says what.
