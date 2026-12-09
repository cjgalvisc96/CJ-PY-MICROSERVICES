"""In-memory `EventPublisher`: the default for unit tests."""

from shopkit.domain.events import DomainEvent


class InMemoryEventPublisher:
    def __init__(self) -> None:
        self.published: list[DomainEvent] = []

    async def publish_all(self, events: list[DomainEvent]) -> None:
        self.published.extend(events)
