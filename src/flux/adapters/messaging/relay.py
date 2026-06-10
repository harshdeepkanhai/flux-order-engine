"""Outbox relay: poll unpublished rows, ship to Kafka, mark published.

This is the second half of the transactional-outbox pattern. The API writes the
order and the outbox row atomically; this relay drains the outbox at-least-once.
"""

import asyncio
import json

from aiokafka import AIOKafkaProducer
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from flux.adapters.db.models import OutboxEvent
from flux.logging import log


async def _drain_once(session: AsyncSession, producer: AIOKafkaProducer) -> int:
    rows = (
        (
            await session.execute(
                select(OutboxEvent).where(OutboxEvent.published.is_(False)).limit(100)
            )
        )
        .scalars()
        .all()
    )
    for ev in rows:
        await producer.send_and_wait(
            ev.type,
            json.dumps(ev.payload).encode(),
            key=str(ev.aggregate_id).encode(),
            headers=[("event_id", str(ev.id).encode()), ("type", ev.type.encode())],
        )
        await session.execute(
            update(OutboxEvent).where(OutboxEvent.id == ev.id).values(published=True)
        )
    await session.commit()
    return len(rows)


async def run_relay(
    sm: async_sessionmaker[AsyncSession],
    bootstrap: str,
    poll_seconds: float = 0.5,
) -> None:
    producer = AIOKafkaProducer(bootstrap_servers=bootstrap)
    await producer.start()
    log.info("relay.started", bootstrap=bootstrap)
    try:
        while True:
            async with sm() as session:
                published = await _drain_once(session, producer)
            if published:
                log.info("relay.published", count=published)
            await asyncio.sleep(poll_seconds)
    finally:
        await producer.stop()
