"""Worker entrypoints — one process per saga participant (microservices).

Run a single role:

    python -m flux.workers relay
    python -m flux.workers inventory
    python -m flux.workers payment
    python -m flux.workers projector

Each role is an independently deployable unit (see ``k8s/``). In Compose they run
as separate services so you can scale or kill them individually.
"""

import asyncio
import sys
from collections.abc import Callable

import aio_pika
from aiokafka import AIOKafkaProducer
from aiokafka.structs import ConsumerRecord

from flux.adapters.db.session import make_engine, make_sessionmaker
from flux.adapters.messaging.consumer import Handler, PoisonHandler, consume
from flux.adapters.messaging.dlq import send_to_retry, setup_dlq
from flux.adapters.messaging.relay import run_relay
from flux.adapters.read_model.projector import make_projector, orders_collection
from flux.config import get_settings
from flux.domain.events import ALL_TOPICS, INVENTORY_RESERVED, ORDER_PLACED
from flux.logging import configure_logging, log
from flux.services.inventory import make_inventory_handler
from flux.services.payment import make_payment_handler

HandlerFactory = Callable[[AIOKafkaProducer], Handler]


def _make_poison_handler(channel: aio_pika.abc.AbstractChannel) -> PoisonHandler:
    async def on_poison(record: ConsumerRecord, exc: Exception) -> None:
        event_id = dict(record.headers or []).get(b"event_id", b"").decode()
        await send_to_retry(
            channel,
            topic=record.topic,
            value=record.value,
            event_id=event_id,
            error=str(exc),
        )
        log.info("dlq.routed", topic=record.topic, event_id=event_id)

    return on_poison


async def run_relay_worker() -> None:
    s = get_settings()
    engine = make_engine(s.pg_dsn)
    sm = make_sessionmaker(engine)
    await run_relay(sm, s.kafka, s.relay_poll_seconds)


async def _run_saga_consumer(
    *, name: str, topics: list[str], group: str, handler_factory: HandlerFactory
) -> None:
    s = get_settings()
    engine = make_engine(s.pg_dsn)
    sm = make_sessionmaker(engine)
    producer = AIOKafkaProducer(bootstrap_servers=s.kafka)
    await producer.start()
    _, channel = await setup_dlq(s.rabbit)
    try:
        await consume(
            name=name,
            topics=topics,
            group=group,
            bootstrap=s.kafka,
            sm=sm,
            handler=handler_factory(producer),
            on_poison=_make_poison_handler(channel),
        )
    finally:
        await producer.stop()


async def run_inventory_worker() -> None:
    await _run_saga_consumer(
        name="inventory",
        topics=[ORDER_PLACED],
        group="inventory",
        handler_factory=make_inventory_handler,
    )


async def run_payment_worker() -> None:
    await _run_saga_consumer(
        name="payment",
        topics=[INVENTORY_RESERVED],
        group="payment",
        handler_factory=make_payment_handler,
    )


async def run_projector_worker() -> None:
    s = get_settings()
    engine = make_engine(s.pg_dsn)
    sm = make_sessionmaker(engine)
    collection = orders_collection(s.mongo)
    _, channel = await setup_dlq(s.rabbit)
    await consume(
        name="projector",
        topics=ALL_TOPICS,
        group="projector",
        bootstrap=s.kafka,
        sm=sm,
        handler=make_projector(collection),
        on_poison=_make_poison_handler(channel),
    )


WORKERS = {
    "relay": run_relay_worker,
    "inventory": run_inventory_worker,
    "payment": run_payment_worker,
    "projector": run_projector_worker,
}


def main() -> None:
    configure_logging(get_settings().log_level)
    if len(sys.argv) != 2 or sys.argv[1] not in WORKERS:
        roles = ", ".join(WORKERS)
        raise SystemExit(f"usage: python -m flux.workers <{roles}>")
    role = sys.argv[1]
    log.info("worker.boot", role=role)
    asyncio.run(WORKERS[role]())


if __name__ == "__main__":
    main()
