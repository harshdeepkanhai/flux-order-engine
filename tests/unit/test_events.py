"""The event envelope and the type→status mapping."""

from uuid import uuid4

from flux.domain.events import ALL_TOPICS, ORDER_CONFIRMED, STATUS_BY_TYPE, Event


def test_event_envelope_defaults() -> None:
    ev = Event(aggregate_id=uuid4(), type="orders.placed", payload={"x": 1})
    assert ev.event_id is not None
    assert ev.occurred_at.tzinfo is not None  # timezone-aware
    assert ev.payload == {"x": 1}


def test_every_topic_has_a_status() -> None:
    assert set(ALL_TOPICS) <= set(STATUS_BY_TYPE)


def test_confirmed_maps_to_confirmed() -> None:
    assert STATUS_BY_TYPE[ORDER_CONFIRMED] == "confirmed"
