---
name: add-use-case
description: >-
  Add a command (write) or query (read) use case to an existing service, with DTOs,
  constructor-injected ports, container wiring, gRPC or event exposure, and tests.
---

# Skill: Add a Use Case

Adds behaviour to an **existing** service. `services/orders` is the reference:
`application/commands.py` (`PlaceOrderCommand`, and the event-driven `ConfirmOrderCommand` /
`RejectOrderCommand`) and `application/queries.py`. Follow `.harness/rules/architecture.md` and `coding-style.md`.

## Decide first

- **Command or query?** A command mutates state and usually publishes events; a query only reads.
- **How is it triggered?** A gRPC call (someone needs the answer now) or an integration event
  (a reaction). A change to `proto/` or to an event's shape is
  additive only; have the `architect` agent review it.

## Steps

### 1. Domain

In `domain/entities.py`, add or extend the aggregate method that expresses the intent, and the domain event it records
(`domain/events.py`, a `shopkit.domain.events.DomainEvent` with a `payload()`). Raise the service's
errors from `domain/exceptions.py`. No framework imports.

### 2. DTOs and ports

- `application/dto.py`: `<Thing>Input` / `<Thing>Output` (`from_entity`).
- Need another service? Declare a `Protocol` in `application/ports.py`; implement it in
  `infrastructure/gateways.py` with the generated stub and `shopkit.rpc.client.insecure_channel`. Never
  import the other service.

### 3. The use case

One class with a single `execute`, in `application/commands.py` or `application/queries.py`:

```python
class CancelOrderCommand:
    def __init__(self, repository: OrderRepository, publisher: EventPublisher) -> None:
        self._repository = repository
        self._publisher = publisher

    async def execute(self, order_id: str) -> OrderOutput:
        order = await get_order_or_raise(self._repository, order_id)
        order.cancel()
        await self._repository.save(order)
        await self._publisher.publish_all(order.pull_events())
        return OrderOutput.from_entity(order)
```

Persist first, publish after. If it is driven by an event, make it idempotent (re-running on an
already-settled aggregate returns without a second effect).

### 4. Wire it

Register a `providers.Factory` (`<verb>_<noun>_command` / `_query`) in `container.py` and inject it into the servicer or into
`build_handlers`.

### 5. Expose it

- **gRPC**: add the RPC and messages to `proto/shop/<svc>/v1/<svc>.proto`, run `task proto:gen`,
  implement the method in `presentation/grpc_api.py` (translate → `execute` → translate).
- **Event**: add `"<EventType>": handler` in `presentation/event_handlers.py`. If the queue does
  not receive that type yet, add it to the subscription's `detail_types` in
  `infra/terraform/modules/environment/main.tf`.
- A new published event needs no infrastructure until someone subscribes.

### 6. Tests

- `tests/unit/`: domain behaviour; the use case with fakes (happy, edge, failure, redelivery if event-driven).
- `tests/unit/test_presentation.py`: the servicer method or handler mapping.
- `tests/integration/`: the adapter if a port was added; extend `test_container.py` if a provider was added.
- User-facing? Extend a journey in `tools/cuj/src/cuj/journeys.py`.

### 7. Signals

Nothing to add: the interceptor and the consumer already measure the new RPC or event type
(`rpc_method` / `event_type` are bounded labels). If it deserves its own objective, add an
SLO (`.harness/rules/operations.md`) — do not add a metric.

## Verify

```bash
task check:quality        # lint, types, dead code, insecure code, coverage >= 97%
task check:architecture   # layers and service independence intact
task proto:check          # stubs match proto/ (if a .proto changed)
```
