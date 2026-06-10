# 0004 — CQRS: a Mongo read model separate from the Postgres write side

- Status: Accepted
- Date: 2026-06-10

## Context

The write side is normalized relational data in Postgres, optimized for the
transactional outbox and integrity constraints. But the common *read* — "what is the
status of order X?" — is a denormalized lookup that has no business contending with
the write path, and may need a different scaling profile (read-heavy, eventually
consistent is fine).

## Decision

Apply **CQRS**: separate the command model from the query model.

- **Command side**: Postgres holds orders + outbox; mutated only by `place_order`.
- **Query side**: a projector consumes every saga event and upserts a single
  denormalized document per order into Mongo, deriving `status` from the event type
  ([projector.py](../../src/flux/adapters/read_model/projector.py)).
- `GET /orders/{id}` reads Mongo and never touches Postgres
  ([main.py](../../src/flux/main.py)).

## Consequences

- (+) Reads and writes scale and evolve independently; the query shape is tuned for
  the access pattern, not the write schema.
- (+) The projection is rebuildable — replay the Kafka log to reconstruct it.
- (−) **Eventual consistency**: a freshly placed order is `202 Accepted` and appears
  in the read model a moment later, once the saga emits its first event. Clients must
  expect a brief window (and a possible `404` immediately after placing). This is an
  accepted, documented trade-off, not a bug.
