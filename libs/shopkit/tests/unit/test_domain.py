from dataclasses import dataclass
from uuid import uuid4

import pytest

from shopkit.domain.entities import AggregateRoot, EntityId
from shopkit.domain.events import DomainEvent
from shopkit.domain.exceptions import DomainValidationError

UUID = "3f2a9c1e-5b7d-4e8a-9c0b-1d2e3f4a5b6c"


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


class ThingId(EntityId):
    prefix = "thing"


def test_generated_ids_are_unique_prefixed_and_round_trip():
    first, second = ThingId.generate(), ThingId.generate()
    assert first != second
    assert str(first).startswith("thing-")
    assert ThingId(str(first)) == first
    assert EntityId.generate().value.startswith("entity-")


def test_generated_ids_sort_in_creation_order():
    ids = [ThingId.generate().value for _ in range(100)]
    assert ids == sorted(ids)


class ThingPartId(EntityId):
    prefix = "thing-part"


def test_a_prefix_may_contain_dashes():
    part = ThingPartId.generate()
    assert ThingPartId(str(part)) == part
    with pytest.raises(DomainValidationError):
        ThingId(str(part))


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "not-an-id",
        UUID,
        f"other-{UUID}",
        "thing-",
        "thing-123",
        f"thing-{UUID.replace('-', '')}",
    ],
)
def test_malformed_ids_are_rejected(raw):
    with pytest.raises(DomainValidationError):
        ThingId(raw)


def test_an_id_must_be_a_string():
    with pytest.raises(DomainValidationError):
        ThingId(uuid4())  # type: ignore[arg-type]
