"""Helpers for emitting events onto Kafka with consistent headers.

Every message carries an ``event_id`` header (the idempotency key) and a ``type``
header (so consumers can route without re-parsing the body).
"""

import json
from uuid import uuid4

from aiokafka import AIOKafkaProducer

from flux.domain.types import JsonDict


def _headers(event_id: str, event_type: str) -> list[tuple[str, bytes]]:
    return [("event_id", event_id.encode()), ("type", event_type.encode())]


async def publish(
    producer: AIOKafkaProducer,
    event_type: str,
    payload: JsonDict,
    *,
    key: str,
    event_id: str | None = None,
) -> str:
    """Publish ``payload`` to the topic named after ``event_type``.

    Returns the generated (or supplied) event_id so callers can log/trace it.
    """
    eid = event_id or str(uuid4())
    await producer.send_and_wait(
        event_type,
        json.dumps(payload).encode(),
        key=key.encode(),
        headers=_headers(eid, event_type),
    )
    return eid
