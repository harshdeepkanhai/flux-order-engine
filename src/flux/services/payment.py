"""Payment saga participant.

Consumes ``inventory.reserved``. On success emits ``payment.completed`` then
``order.confirmed``. On decline it compensates: ``payment.failed`` +
``inventory.released`` (release the held stock) + ``order.cancelled``.
"""

from collections.abc import Awaitable, Callable

from aiokafka import AIOKafkaProducer

from flux.adapters.messaging.publisher import publish
from flux.domain.events import (
    INVENTORY_RELEASED,
    ORDER_CANCELLED,
    ORDER_CONFIRMED,
    PAYMENT_COMPLETED,
    PAYMENT_FAILED,
)
from flux.domain.saga import payment_can_charge
from flux.domain.types import Headers, JsonDict
from flux.logging import log


def make_payment_handler(
    producer: AIOKafkaProducer,
) -> Callable[[JsonDict, Headers], Awaitable[None]]:
    async def handle(payload: JsonDict, headers: Headers) -> None:
        order_id = payload["order_id"]
        if payment_can_charge(payload["amount_cents"]):
            log.info("payment.completed", order_id=order_id)
            await publish(producer, PAYMENT_COMPLETED, payload, key=order_id)
            await publish(producer, ORDER_CONFIRMED, payload, key=order_id)
        else:
            log.info("payment.failed", order_id=order_id)
            await publish(producer, PAYMENT_FAILED, payload, key=order_id)
            # Compensate the earlier inventory reservation, then cancel.
            await publish(producer, INVENTORY_RELEASED, payload, key=order_id)
            await publish(
                producer,
                ORDER_CANCELLED,
                {**payload, "reason": "payment_declined"},
                key=order_id,
            )

    return handle
