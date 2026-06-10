# 0002 — Kafka for facts, RabbitMQ for tasks

- Status: Accepted
- Date: 2026-06-10

## Context

The system has two distinct messaging needs, and they pull in opposite directions:

1. **Saga events** (`orders.placed`, `payment.completed`, …) are *facts* — an
   immutable record of what happened. New consumers (analytics, a fraud model) may
   want to replay history. Order per entity matters.
2. **Failure handling** needs *retry with delay* and a *quarantine* for poison
   messages, so a single bad message never blocks a partition forever.

## Decision

Use **Kafka** (Redpanda locally) for the event log and **RabbitMQ** for retry/DLQ.

- Kafka is a durable, replayable, partitioned log. Keying events by `order_id`
  preserves per-order ordering; consumer groups let each service track its own
  offset and replay from the beginning.
- RabbitMQ gives per-message TTL and dead-letter exchanges out of the box. A failed
  message goes to a `retry` queue (TTL 10s); on expiry it dead-letters into `dlq`
  for inspection ([dlq.py](../../src/flux/adapters/messaging/dlq.py)).

## Consequences

- (+) Right tool per job: replayable history vs. transient routing with TTL/DLQ.
- (+) A poison message is parked in `dlq` instead of looping on the Kafka partition.
- (−) Two brokers to run and reason about. Justified by the semantic mismatch —
  bolting delay-queues onto Kafka, or replay onto RabbitMQ, is more friction than
  operating each for what it is good at.
