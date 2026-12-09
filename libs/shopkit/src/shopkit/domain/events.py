"""Domain events and the port used to publish them across service boundaries."""

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable
from uuid import UUID, uuid4


@dataclass(frozen=True, kw_only=True)
class DomainEvent:
    """A fact that happened in the domain; subclasses add JSON-friendly payload fields."""

    event_id: UUID = field(default_factory=uuid4)
    occurred_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @property
    def name(self) -> str:
        return type(self).__name__

    def payload(self) -> dict[str, Any]:
        """The event's own fields: the integration contract other services consume."""
        data = asdict(self)
        data.pop("event_id")
        data.pop("occurred_at")
        return data


@runtime_checkable
class EventPublisher(Protocol):
    """Publishes domain events to whoever subscribed; the domain never sees the bus."""

    async def publish_all(self, events: list[DomainEvent]) -> None: ...
