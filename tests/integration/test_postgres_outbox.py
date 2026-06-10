"""End-to-end of the write side against real Postgres (asyncpg).

Verifies what SQLite cannot: server-side defaults, the JSON column under asyncpg,
and the composite primary key on the idempotency ledger.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from flux.adapters.db.models import OutboxEvent, ProcessedEvent
from flux.application.place_order import place_order


async def test_place_order_persists_outbox(engine: AsyncEngine) -> None:
    sm = async_sessionmaker(engine, expire_on_commit=False)
    async with sm() as session:
        order = await place_order(session, "integration-cust", 7_500)

    async with sm() as session:
        rows = (
            (await session.execute(select(OutboxEvent).where(OutboxEvent.aggregate_id == order.id)))
            .scalars()
            .all()
        )
    assert len(rows) == 1
    assert rows[0].created_at is not None  # server_default func.now() applied


async def test_idempotency_ledger_rejects_duplicates(engine: AsyncEngine) -> None:
    sm = async_sessionmaker(engine, expire_on_commit=False)
    async with sm() as session:
        session.add(ProcessedEvent(consumer="inventory", event_id="evt-1"))
        await session.commit()

    with pytest.raises(IntegrityError):
        async with sm() as session:
            session.add(ProcessedEvent(consumer="inventory", event_id="evt-1"))
            await session.commit()
