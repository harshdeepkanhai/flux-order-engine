# 0001 — Transactional outbox for reliable event publishing

- Status: Accepted
- Date: 2026-06-10

## Context

Placing an order must do two things: change state (write the order row) and announce
that change (publish `orders.placed` so the saga can proceed). The naive approach is
a **dual write** — `INSERT` into Postgres, then `produce()` to Kafka:

```python
await session.commit()          # (1) state changed
await producer.send(event)      # (2) event announced
```

There is no transaction spanning a database and a broker. A crash, timeout, or
deploy between (1) and (2) leaves the system inconsistent:

- crash after (1), before (2) → order exists, **no event** → saga never runs (lost event)
- retry after a flaky (2) → order exists, **two events** → double charge (duplicate)

## Decision

Write the event to an **outbox table in the same transaction** as the state change,
then publish asynchronously from there.

1. `place_order` inserts the `Order` and an `OutboxEvent` row atomically
   ([place_order.py](../../src/flux/application/place_order.py)).
2. A separate **relay** polls unpublished rows, ships them to Kafka, and flips
   `published = true` ([relay.py](../../src/flux/adapters/messaging/relay.py)).
3. Consumers are **idempotent** via a `processed_events` ledger keyed by
   `(consumer, event_id)` ([consumer.py](../../src/flux/adapters/messaging/consumer.py)).

"State changed" and "event recorded" are now a single atomic fact. The relay gives
**at-least-once** delivery; idempotent consumers make the *effect* exactly-once.

## Consequences

- (+) No lost or phantom events; the order DB is the single source of truth.
- (+) The broker can be down when the order is placed — the outbox buffers it.
- (−) Publish latency = poll interval (mitigated: short interval; upgrade path is
  logical-decoding CDC, e.g. Debezium, to eliminate polling).
- (−) An extra table and a relay process to operate.
