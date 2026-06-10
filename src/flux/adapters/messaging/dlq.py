"""RabbitMQ retry/dead-letter wiring.

A poison message is routed to ``retry`` (TTL 10s); on TTL expiry it dead-letters
into ``dlq`` where it is quarantined for inspection instead of looping forever on
the Kafka partition.
"""

import json

import aio_pika

RETRY_TTL_MS = 10_000


async def setup_dlq(
    url: str,
) -> tuple[aio_pika.abc.AbstractRobustConnection, aio_pika.abc.AbstractChannel]:
    conn = await aio_pika.connect_robust(url)
    ch = await conn.channel()
    await ch.declare_exchange("dlx", aio_pika.ExchangeType.DIRECT, durable=True)
    await ch.declare_queue("dlq", durable=True)
    retry = await ch.declare_queue(
        "retry",
        durable=True,
        arguments={
            "x-message-ttl": RETRY_TTL_MS,
            "x-dead-letter-exchange": "",
            "x-dead-letter-routing-key": "dlq",
        },
    )
    await retry.bind("dlx", "retry")
    return conn, ch


async def send_to_retry(
    channel: aio_pika.abc.AbstractChannel,
    *,
    topic: str,
    value: bytes,
    event_id: str,
    error: str,
) -> None:
    """Publish a failed message into the retry queue with diagnostic headers."""
    exchange = await channel.get_exchange("dlx")
    await exchange.publish(
        aio_pika.Message(
            body=value,
            headers={"x-original-topic": topic, "x-event-id": event_id, "x-error": error[:500]},
            content_type="application/json",
        ),
        routing_key="retry",
    )


def describe(value: bytes) -> str:
    try:
        return json.dumps(json.loads(value))
    except ValueError:
        return value.decode("utf-8", "replace")
