"""The place-order use-case writes the order AND its outbox event atomically.

Runs against in-memory SQLite (StaticPool keeps one connection so the schema
survives across sessions) — no Postgres needed for this unit-level check.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from flux.adapters.db.models import Base, Order, OutboxEvent
from flux.application.place_order import place_order
from flux.domain.events import ORDER_PLACED


@pytest.fixture
async def sessionmaker() -> async_sessionmaker:
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def test_order_and_outbox_written_together(sessionmaker: async_sessionmaker) -> None:
    async with sessionmaker() as session:
        order = await place_order(session, "cust-1", 4_200)

    async with sessionmaker() as session:
        orders = (await session.execute(select(Order))).scalars().all()
        outbox = (await session.execute(select(OutboxEvent))).scalars().all()

    assert len(orders) == 1
    assert orders[0].id == order.id
    assert orders[0].status == "placed"

    assert len(outbox) == 1
    ev = outbox[0]
    assert ev.type == ORDER_PLACED
    assert ev.aggregate_id == order.id
    assert ev.published is False
    assert ev.payload == {
        "order_id": str(order.id),
        "customer_id": "cust-1",
        "amount_cents": 4_200,
    }


async def test_outbox_row_starts_unpublished(sessionmaker: async_sessionmaker) -> None:
    async with sessionmaker() as session:
        await place_order(session, "cust-2", 100)

    async with sessionmaker() as session:
        pending = (
            (await session.execute(select(OutboxEvent).where(OutboxEvent.published.is_(False))))
            .scalars()
            .all()
        )
    assert len(pending) == 1
