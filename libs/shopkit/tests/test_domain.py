from dataclasses import dataclass
from uuid import uuid4

import pytest

from shopkit.domain import AggregateRoot, DomainEvent, DomainValidationError, EntityId


@dataclass(frozen=True, kw_only=True)
class SomethingHappened(DomainEvent):
    thing_id: str


def test_aggregate_records_and_pulls_events_once():
    aggregate = AggregateRoot()
    aggregate.record_event(SomethingHappened(thing_id="t-1"))

    events = aggregate.pull_events()

    assert [e.name for e in events] == ["SomethingHappened"]
    assert aggregate.pull_events() == []


def test_event_payload_contains_only_its_own_fields():
    assert SomethingHappened(thing_id="t-1").payload() == {"thing_id": "t-1"}


def test_entity_id_round_trips_and_validates():
    raw = uuid4()
    assert str(EntityId.from_string(str(raw))) == str(raw)
    assert EntityId.generate() != EntityId.generate()
    with pytest.raises(DomainValidationError):
        EntityId.from_string("not-a-uuid")
    with pytest.raises(DomainValidationError):
        EntityId("nope")  # type: ignore[arg-type]
