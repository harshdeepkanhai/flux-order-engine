"""Use-case: place an order and record its event atomically.

The order row and the outbox row are written inside a SINGLE transaction. If we
instead wrote to the DB and *then* published to Kafka, a crash between the two
steps would lose or duplicate the event — the classic dual-write bug.
"""

from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from flux.adapters.db.models import Order, OutboxEvent
from flux.domain.events import ORDER_PLACED


async def place_order(session: AsyncSession, customer_id: str, amount_cents: int) -> Order:
    async with session.begin():
        order = Order(customer_id=customer_id, amount_cents=amount_cents)
        session.add(order)
        await session.flush()  # populate order.id before we reference it
        session.add(
            OutboxEvent(
                id=uuid4(),
                aggregate_id=order.id,
                type=ORDER_PLACED,
                payload={
                    "order_id": str(order.id),
                    "customer_id": customer_id,
                    "amount_cents": amount_cents,
                },
            )
        )
    return order
