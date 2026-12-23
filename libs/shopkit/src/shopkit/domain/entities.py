"""Base classes for aggregates and their identities — pure Python."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, Self
from uuid import UUID, uuid4

from shopkit.domain.exceptions import DomainValidationError

if TYPE_CHECKING:
    from shopkit.domain.events import DomainEvent


@dataclass(frozen=True, slots=True)
class EntityId:
    """An immutable identity of the form ``<prefix>-<uuid>``, e.g. ``order-3f2a9c1e-…``.

    Subclass per aggregate and set ``prefix``: an id then says what it identifies, and
    the id of one aggregate is never accepted as another's.
    """

    prefix: ClassVar[str] = "entity"

    value: str

    def __post_init__(self) -> None:
        prefix, _, suffix = str(self.value).partition("-")
        try:
            valid = prefix == self.prefix and str(UUID(suffix)) == suffix
        except ValueError:
            valid = False
        if not valid:
            raise DomainValidationError(f"Invalid {type(self).__name__}: {self.value!r}")

    @classmethod
    def generate(cls) -> Self:
        return cls(f"{cls.prefix}-{uuid4()}")

    def __str__(self) -> str:
        return self.value


class AggregateRoot:
    """Base for aggregate roots; records domain events for later publication."""

    def __init__(self) -> None:
        self._events: list[DomainEvent] = []

    def record_event(self, event: DomainEvent) -> None:
        self._events.append(event)

    def pull_events(self) -> list[DomainEvent]:
        events = list(self._events)
        self._events.clear()
        return events
