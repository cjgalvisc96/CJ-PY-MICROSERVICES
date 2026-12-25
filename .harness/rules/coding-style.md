# Rule: Coding Style

Enforced by `task check:linter` (ruff), `task check:types` (pyright), `task check:deadcode`
(vulture) and `task check:sast` (bandit). `task fix:linter` auto-fixes what it can. Do not relax
their configuration to pass.

## Python

- Python 3.14, line length 100, formatted by `ruff format`.
- Full type hints on every function. `Any` only at untyped library seams (boto3 resources,
  `grpc.aio` contexts), never to dodge a real type error.
- No dead code: vulture runs on `libs/shopkit/src`, `services`, `tools`. Delete, don't comment out.
- `async` for all I/O. boto3 is synchronous: call it through `asyncio.to_thread` inside the
  adapter, never from a use case.

## Naming

- Use cases: `<Verb><Noun>Command` (writes) / `<Verb><Noun>Query` (reads), one public `execute`.
- Ports are named for what the application needs: repositories are `ABC`s (`OrderRepository`),
  gateways and the `EventPublisher` are `Protocol`s (`InventoryGateway`). Adapters are named for
  the technology and subclass their repository or gateway port (`DynamoOrderRepository`,
  `GrpcInventoryGateway`).
- Providers say what they build: `place_order_command`, `get_order_query`, `order_repository`.
- Domain events are past-tense facts (`OrderPlaced`, `PaymentDeclined`); that class name is the
  EventBridge `detail-type`.
- DTOs: `<Thing>Input` / `<Thing>Output`, with `from_entity` on outputs.
- Tests: `test_<behaviour_in_plain_words>`.

## Domain modelling

- Aggregates extend `shopkit.domain.entities.AggregateRoot`, change state only through
  intention-revealing methods, and record events that the use case pulls and publishes.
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

- A module-level `logger = get_logger(__name__)` (`shopkit.observability.logging`); one JSON
  object per line on stdout.
- The message is a stable event name (`order.placed`); data goes in `extra={...}`.
- Never log secrets or payment tokens. `trace_id`, `span_id` and `transaction_id` are added for
  you — do not pass them by hand.

## Configuration

- Settings extend `shopkit.config.ServiceSettings` (pydantic-settings, environment variables).
  Resource names are derived with `self.resource("<suffix>")` from `resource_prefix`, never
  hard-coded per environment.

## Design principles

Every change is judged against these. Each one says what it means **in this codebase**.

| Principle | What it means here |
|---|---|
| **SOLID** | One reason to change per class (a use case does one thing); depend on ports, not adapters; small interfaces; a new behaviour is a new class, not a flag in an old one. |
| **DRY** | One source of truth for a rule or a value. Share through `shopkit` or a contract — but three similar lines are better than a wrong abstraction. |
| **KISS** | The simplest arrangement that meets today's requirement. If a function does the job of a class, write the function. |
| **YAGNI** | Nothing for a hypothetical future: no unused parameter, option, layer or extension point. |
| **Low coupling** | Services know each other only through `proto/` contracts and events; layers only point inward; dependencies arrive through the constructor. |
| **High cohesion** | What changes together lives together: one service per business capability, one file per kind of thing inside a layer. |
| **Modularity** | A service is a self-contained vertical slice that can be added, deployed or deleted without editing the others. |
| **Extensibility** | Extend by adding — a use case, an adapter behind an existing port, a service — not by modifying working code. The ports are the extension points; do not invent more. |
| **Legibility** | Code is read far more than written: intention-revealing names, short functions, no cleverness, comments only for the *why*. |
| **Design patterns** | Use the ones already here (ports & adapters, repository, CQRS-style commands and queries, dependency injection, domain events, choreographed saga) and add another only when it removes **real** coupling or duplication. |

### Without overengineering

Overengineering is a **defect**, not sophistication. When two principles pull apart, the simpler
code wins. Before adding an abstraction, an indirection or a pattern, check that:

- it removes duplication or coupling that exists **today**, in at least two places;
- the code is easier to read with it than without it;
- nothing already in the project does the job.

If any answer is no, do not add it.

## Infrastructure as code

- YAML: two-space indent, a comment for every non-obvious value, chart versions pinned.
- HCL: `terraform fmt`; resources created with `for_each` over a map, not copy-pasted.
- Comments say *why*; the code says what.
