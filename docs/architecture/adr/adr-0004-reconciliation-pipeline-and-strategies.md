# ADR-0004 — Staged reconciliation and mode-specific strategies

**ADR identifier.** ADR-0004

**Status.** Accepted at the logical design level in the approved architecture baseline. Implementation verification is pending.

## Context

Matching uses different identity rules by mode, while validation, normalization and original-accountability guarantees apply across modes.

## Decision

Use preliminary and data-dependent gates. Apply explicit normalization and conversion to working values before applicable deduplication, final key checks and residual duplicate policy. Dispatch key-based, row-position or keyless multiset strategy. Compare established pairs separately from preparation, keeping precedence and independent tolerance operands. Reconcile once into mutually exclusive primary outcomes plus overlapping diagnostics.

## Alternatives considered

The product decisions expressly reject approximate matching for key identities, arbitrary ambiguous residual pairing and inapplicable tolerances in keyless mode. A combined match-and-mutate pipeline is a comparison identified during consolidation.

## Decision rationale

Keeping preparation separate prevents partial publication and makes mode-specific eligibility and rule explanations testable. H-01 through H-04 fix gate, classification, exact-first attribution and numeric operand behavior.

## Consequences

Keyed matching preserves valid normalized identities, position tracks eligible ingested order and keyless results preserve multiplicity and contributors. Acceptance evaluation occurs over authoritative result evidence.

## Trade-offs

Global ordering and duplicate visibility constrain chunking. Signature acceleration needs equality confirmation. Decisions 49–63 and the existing H-01–H-04 decisions settle the applicable duplicate, null, rounding, threshold and status semantics. Physical bulk encoding and matching performance remain implementation concerns.

## Related requirements

R04, R05, R06, R07, R08, R09, R10, R11. [Approved requirements index](../../requirements/README.md#documented-specifications) · [Requirements-to-architecture traceability](../requirements-architecture-traceability.md)

## Related architecture documents

[Processing pipeline](../reconciliation-engine-design.md#processing-pipeline) · [Matching strategies](../reconciliation-engine-design.md#matching-strategies) · [R11 worked examples](../../requirements/R11-reconciliation-engine.md#examples-and-edge-cases)

## Implementation validation requirements

Verify both validation gates, original and eligible populations, role-specific conversion and null handling, exact-first results and worked numeric examples. Resolve affected physical and product details before encoding a policy.

## Conditions for revisiting

An approved new matching mode or measured processing approach requires changing orchestration while preserving existing mode semantics.
