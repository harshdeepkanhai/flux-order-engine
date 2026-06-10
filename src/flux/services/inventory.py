"""Inventory saga participant.

Consumes ``orders.placed``. Reserves stock and emits ``inventory.reserved``, or
fails and emits both ``inventory.failed`` and the compensating ``order.cancelled``.
"""

from collections.abc import Awaitable, Callable

from aiokafka import AIOKafkaProducer

from flux.adapters.messaging.publisher import publish
from flux.domain.events import (
    INVENTORY_FAILED,
    INVENTORY_RESERVED,
    ORDER_CANCELLED,
)
from flux.domain.saga import inventory_can_reserve
from flux.domain.types import Headers, JsonDict
from flux.logging import log


def make_inventory_handler(
    producer: AIOKafkaProducer,
) -> Callable[[JsonDict, Headers], Awaitable[None]]:
    async def handle(payload: JsonDict, headers: Headers) -> None:
        order_id = payload["order_id"]
        if inventory_can_reserve(payload["amount_cents"]):
            log.info("inventory.reserved", order_id=order_id)
            await publish(producer, INVENTORY_RESERVED, payload, key=order_id)
        else:
            log.info("inventory.failed", order_id=order_id)
            await publish(producer, INVENTORY_FAILED, payload, key=order_id)
            await publish(
                producer,
                ORDER_CANCELLED,
                {**payload, "reason": "out_of_stock"},
                key=order_id,
            )

    return handle
