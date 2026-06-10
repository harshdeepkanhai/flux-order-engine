"""The projector derives read-model status from the event type header."""

from flux.adapters.read_model.projector import make_projector
from flux.domain.events import ORDER_CONFIRMED, PAYMENT_FAILED


class FakeCollection:
    """Minimal stand-in capturing the last update_one call."""

    def __init__(self) -> None:
        self.calls: list[tuple[dict, dict, bool]] = []

    async def update_one(self, flt: dict, update: dict, upsert: bool = False) -> None:
        self.calls.append((flt, update, upsert))


async def test_projector_sets_status_from_type_header() -> None:
    col = FakeCollection()
    handle = make_projector(col)  # type: ignore[arg-type]

    await handle({"order_id": "o1"}, {b"type": ORDER_CONFIRMED.encode()})

    flt, update, upsert = col.calls[-1]
    assert flt == {"_id": "o1"}
    assert update["$set"]["status"] == "confirmed"
    assert update["$push"]["history"] == ORDER_CONFIRMED
    assert upsert is True


async def test_projector_unknown_type_defaults_to_updated() -> None:
    col = FakeCollection()
    handle = make_projector(col)  # type: ignore[arg-type]

    await handle({"order_id": "o2"}, {b"type": b"something.weird"})
    assert col.calls[-1][1]["$set"]["status"] == "updated"


async def test_projector_handles_payment_failed() -> None:
    col = FakeCollection()
    handle = make_projector(col)  # type: ignore[arg-type]

    await handle({"order_id": "o3"}, {b"type": PAYMENT_FAILED.encode()})
    assert col.calls[-1][1]["$set"]["status"] == "payment_failed"
