# ADR-0002 — Polars data processing and Pydantic contracts

**ADR identifier.** ADR-0002

**Status.** Accepted at the logical design level in the approved architecture baseline. Implementation verification is pending.

## Context

DiffIQ handles bulk tabular values alongside structured configuration and validation evidence.

## Decision

Use Polars as the sole primary dataframe engine. Use Pydantic v2 for structured configuration, metadata and small logical envelopes. Represent bulk rows, per-cell evidence and dispositions in columnar structures.

## Alternatives considered

The approved technology design excludes a second primary dataframe engine and individual Pydantic rows/cells for bulk data. An all-object processing path is a consolidation comparison, without a recorded alternate implementation.

## Decision rationale

Separate structured validation from columnar computation and avoid bulk per-record object overhead. Keep rules and schema validation explicit.

## Consequences

Adapter contracts and core semantics stay stable while physical representation can evolve. Python 3.12, dependency locking and toolchain verification remain part of the baseline.

## Trade-offs

Conversions, nulls, ordering, decimal safety and memory costs must be checked with representative workloads. Physical layouts and native semantics need validation.

## Related requirements

R02, R03, R09, R11, R15, R16. [Approved requirements index](../../requirements/README.md#documented-specifications) · [Requirements-to-architecture traceability](../requirements-architecture-traceability.md)

## Related architecture documents

[Technology stack](../technology-stack.md#approved-selections) · [Data contracts](../data-model-and-contracts.md#conventions) · [Processing strategy](../performance-and-scalability-design.md#processing-strategy)

## Implementation validation requirements

Confirm locked dependency compatibility on candidate platforms, typed boundary behavior and semantic equivalence of vectorized results to fixture oracles.

## Conditions for revisiting

Evidence that required semantics or environments cannot be supported safely under the approved technology baseline.
