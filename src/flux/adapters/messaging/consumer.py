"""Idempotent Kafka consumer base.

Each message is processed at most once *in effect*: before handling, the consumer
checks the ``processed_events`` ledger; after handling, it records the event_id in
the same DB transaction. Handler failures route the message to the DLQ instead of
blocking the partition.
"""

import json
from collections.abc import Awaitable, Callable

from aiokafka import AIOKafkaConsumer
from aiokafka.structs import ConsumerRecord
from sqlalchemy import insert, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from flux.adapters.db.models import ProcessedEvent
from flux.domain.types import Headers, JsonDict
from flux.logging import log

# (payload, headers) -> None
Handler = Callable[[JsonDict, Headers], Awaitable[None]]
# (record, exception) -> None
PoisonHandler = Callable[[ConsumerRecord, Exception], Awaitable[None]]


async def _noop_poison(record: ConsumerRecord, exc: Exception) -> None:  # pragma: no cover
    log.error("consumer.poison_dropped", topic=record.topic, error=str(exc))


async def consume(
    *,
    name: str,
    topics: list[str],
    group: str,
    bootstrap: str,
    sm: async_sessionmaker[AsyncSession],
    handler: Handler,
    on_poison: PoisonHandler = _noop_poison,
) -> None:
    consumer = AIOKafkaConsumer(
        *topics,
        bootstrap_servers=bootstrap,
        group_id=group,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    await consumer.start()
    log.info("consumer.started", name=name, topics=topics, group=group)
    try:
        async for msg in consumer:
            headers = dict(msg.headers or [])
            event_id = headers.get(b"event_id", b"").decode()
            async with sm() as session:
                already = await session.scalar(
                    select(ProcessedEvent).where(
                        ProcessedEvent.consumer == name,
                        ProcessedEvent.event_id == event_id,
                    )
                )
                if already:
                    log.info("consumer.skip_duplicate", name=name, event_id=event_id)
                    await consumer.commit()
                    continue
                try:
                    await handler(json.loads(msg.value), headers)
                    await session.execute(
                        insert(ProcessedEvent).values(consumer=name, event_id=event_id)
                    )
                    await session.commit()
                    await consumer.commit()
                except Exception as exc:
                    log.error("consumer.handler_failed", name=name, error=str(exc))
                    await on_poison(msg, exc)
                    await consumer.commit()  # don't block the partition on a poison message
    finally:
        await consumer.stop()
