# 0003 — Saga choreography over a central orchestrator

- Status: Accepted
- Date: 2026-06-10

## Context

The order lifecycle spans three steps that must run in order and roll back on
failure: reserve inventory → charge payment → confirm. This is a distributed
transaction; a two-phase commit across services is not viable. We need a saga.

Two shapes exist:

- **Orchestration** — a central coordinator calls each service and tracks the saga
  state machine in one place.
- **Choreography** — each service reacts to events and emits the next event; no
  central brain. Compensation is just another event.

## Decision

Use **choreography**. Each participant owns one transition:

- inventory consumes `orders.placed` → emits `inventory.reserved` **or**
  `inventory.failed` + `order.cancelled`
  ([inventory.py](../../src/flux/services/inventory.py))
- payment consumes `inventory.reserved` → emits `payment.completed` + `order.confirmed`,
  **or** compensates with `payment.failed` + `inventory.released` + `order.cancelled`
  ([payment.py](../../src/flux/services/payment.py))
- the projector consumes everything and maintains the read model (see
  [ADR-0004](0004-cqrs-read-model.md))

## Consequences

- (+) Services stay autonomous and independently deployable; adding a participant
  means subscribing to an event, not editing a coordinator.
- (+) No single point of failure or central bottleneck.
- (−) The end-to-end saga is **emergent**, not written down in one file — harder to
  see the whole flow. Mitigated by: canonical event-type constants in one module
  ([events.py](../../src/flux/domain/events.py)), structured logs, and a documented
  state diagram in the README. At larger scale, add distributed tracing.
