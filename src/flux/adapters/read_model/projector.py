"""CQRS read side: project every saga event into a denormalized Mongo document.

Queries hit this collection and never touch the Postgres write side, so the two
scale independently. Status is derived from the event ``type`` header.
"""

from collections.abc import Awaitable, Callable
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorCollection

from flux.domain.events import STATUS_BY_TYPE
from flux.domain.types import Headers, JsonDict

OrdersCollection = AsyncIOMotorCollection[dict[str, Any]]


def orders_collection(mongo_url: str) -> OrdersCollection:
    client: AsyncIOMotorClient[dict[str, Any]] = AsyncIOMotorClient(mongo_url)
    return client.flux.orders


def make_projector(
    collection: OrdersCollection,
) -> Callable[[JsonDict, Headers], Awaitable[None]]:
    async def handle(payload: JsonDict, headers: Headers) -> None:
        event_type = headers.get(b"type", b"").decode()
        status = STATUS_BY_TYPE.get(event_type, "updated")
        order_id = payload["order_id"]
        await collection.update_one(
            {"_id": order_id},
            {"$set": {**payload, "status": status}, "$push": {"history": event_type}},
            upsert=True,
        )

    return handle
