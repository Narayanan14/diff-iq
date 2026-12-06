# ADR-0006 — Session ownership, retention and explicit clearing

**ADR identifier.** ADR-0006

**Status.** Accepted at the logical design level in the approved architecture baseline. Implementation verification is pending.

## Context

Unauthenticated use needs isolated data, understandable freshness and safe resource lifetime across results, failures and exports.

## Decision

Keep data and resources session-scoped without permanent storage. Decision 21 retains only the latest successful complete result subject to resources, with stale access bound to its own version evidence. Preserve independent workflow, validation, attempt, result freshness, acceptance and export states. Decision 22 disables explicit clearing at the UI and rejects it at the service boundary during an active reconciliation or export.

## Alternatives considered

M-04 considered withdrawal on replacement versus session retention. M-06 considered temporarily disabling clear, cooperative cancellation, and delayed cleanup or revocation. Decisions 21 and 22 record the approved choices. Reference counters, leases and result-owned copies remain candidate mechanisms.

## Decision rationale

Users can inspect earlier successful evidence after inputs change, while explicit clearing cannot invalidate active operations.

## Consequences

One active reconciliation per session and resource-aware global admission apply. Cleanup, expiry, abandonment and failure handling preserve active ownership separately from explicit clearing. Eviction withdraws whole-result access before releasing required evidence.

## Trade-offs

A stale result can consume resources while a new run prepares. Holding active evidence can delay cleanup, and in-process timeout and abandonment guarantees require validation.

## Related requirements

R02, R11, R14, R16, R17, R18. [Approved requirements index](../../requirements/README.md#documented-specifications) · [Requirements-to-architecture traceability](../requirements-architecture-traceability.md)

## Related architecture documents

[Session state](../session-and-state-management.md#independent-state-dimensions) · [Latest-result retention](../session-and-state-management.md#latest-result-retention) · [Active clearing](../session-and-state-management.md#active-operation-clearing--m-06)

## Implementation validation requirements

Verify interleaved admission, result publication, clear, eviction, failure, export and abandoned-session release in isolated sessions. Establish actual timeout capability before offering cancellation.

## Conditions for revisiting

Approved retention or clearing policies change, or the initial runtime cannot provide ownership protection with validated constraints.
