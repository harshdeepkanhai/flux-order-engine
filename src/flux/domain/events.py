"""The saga's vocabulary: the event envelope and the canonical type strings.

This module is pure domain — no FastAPI, Kafka, SQLAlchemy or Mongo imports. The
dependency arrow points inward: adapters import these names, never the reverse.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class Event(BaseModel):
    """A single immutable fact in the order lifecycle."""

    event_id: UUID = Field(default_factory=uuid4)
    aggregate_id: UUID
    type: str
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    payload: dict[str, Any]


# Canonical type strings. These double as Kafka topic names.
ORDER_PLACED = "orders.placed"
INVENTORY_RESERVED = "inventory.reserved"
INVENTORY_FAILED = "inventory.failed"
INVENTORY_RELEASED = "inventory.released"
PAYMENT_COMPLETED = "payment.completed"
PAYMENT_FAILED = "payment.failed"
ORDER_CONFIRMED = "order.confirmed"
ORDER_CANCELLED = "order.cancelled"

# Every topic the read-model projector subscribes to (CQRS query side).
ALL_TOPICS = [
    ORDER_PLACED,
    INVENTORY_RESERVED,
    INVENTORY_FAILED,
    INVENTORY_RELEASED,
    PAYMENT_COMPLETED,
    PAYMENT_FAILED,
    ORDER_CONFIRMED,
    ORDER_CANCELLED,
]

# Event type -> order status, used by the projector to derive the read model.
STATUS_BY_TYPE: dict[str, str] = {
    ORDER_PLACED: "placed",
    INVENTORY_RESERVED: "inventory_reserved",
    INVENTORY_FAILED: "inventory_failed",
    INVENTORY_RELEASED: "inventory_released",
    PAYMENT_COMPLETED: "payment_completed",
    PAYMENT_FAILED: "payment_failed",
    ORDER_CONFIRMED: "confirmed",
    ORDER_CANCELLED: "cancelled",
}
