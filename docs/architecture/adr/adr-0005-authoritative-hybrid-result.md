# ADR-0005 — Authoritative hybrid result and shared queries

**ADR identifier.** ADR-0005

**Status.** Accepted at the logical design level in the approved architecture baseline. Implementation verification is pending.

## Context

Dashboard, investigation and export need consistent counts and complete traceability without materializing expanded objects for every cell.

## Decision

Publish one complete authoritative logical result with binding to the effective snapshot, original and working evidence, compact outcomes, diagnostics and aggregates. Treat acceptance verdict independently of execution status. Materialize query detail from retained evidence with full-scope filtering and sorting before pagination.

## Alternatives considered

Prior designs compare pinned immutable references with result-owned columnar evidence, and compact columns with bitmaps as implementation candidates. Fully expanded cell objects are an approach the approved logical design avoids.

## Decision rationale

Shared evidence prevents reconciliation drift among consumers. Separating logical results from physical storage allows memory and access behavior to be measured.

## Consequences

A read, filter or export can project or explain evidence without rerunning matching or recalculating canonical outcomes. Complete publication includes required lineage.

## Trade-offs

Pinned backing data can keep larger allocations live. Result-owned projections may cost peak memory or omit required evidence if incomplete. Cell encoding and numeric behavior remain open.

## Related requirements

R11, R12, R13, R14, R16. [Approved requirements index](../../requirements/README.md#documented-specifications) · [Requirements-to-architecture traceability](../requirements-architecture-traceability.md)

## Related architecture documents

[Hybrid representation](../result-and-metrics-design.md#hybrid-representation) · [Metrics](../result-and-metrics-design.md#accountability-and-metrics) · [Result queries](../result-and-metrics-design.md#result-query-and-consumption)

## Implementation validation requirements

Resolve M-01 before metrics and configurable acceptance implementation. Verify denominators and outcome conservation against approved fixtures, mode-specific applicability, equivalence of dashboard/investigation/export and peak memory across replacement.

## Conditions for revisiting

Benchmarks or completeness checks show the candidate representation cannot support required safe publication and detail access.
