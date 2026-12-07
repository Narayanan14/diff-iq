# ADR-0003 — Source-independent datasets and original lineage

**ADR identifier.** ADR-0003

**Status.** Accepted at the logical design level in the approved architecture baseline. Implementation verification is pending.

## Context

Excel and delimited inputs require different parsing workflows. Core comparisons and reports need stable original identity and fidelity.

## Decision

Use format adapters behind the dataset management contract. Preserve immutable ingested originals, original location metadata and stable record and column identity scoped to the dataset version. Keep metadata in a separate namespace, preserve references through derived views and resolve all result evidence against its original version. Schema inference is core-owned and available without optional profiling.

## Alternatives considered

Format-specific core implementations and replacing originals with normalized values are consolidation comparisons. No historical selection between physical lineage encodings is recorded.

## Decision rationale

The core can reconcile same- or cross-format datasets using the same interface. Original provenance supports excluded records, diagnostics, query results and detailed exports.

## Consequences

Ingestion owns format details and publishes valid dataset versions. Reparse replaces affected active evidence and marks retained results stale. Working views can share unchanged columnar data.

## Trade-offs

Lineage metadata and version access cost resources. Excel native/display handling, multiline references, cache detection and physical identity remain implementation concerns.

## Related requirements

R01, R02, R03, R05, R06, R11, R13, R14. [Approved requirements index](../../requirements/README.md#documented-specifications) · [Requirements-to-architecture traceability](../requirements-architecture-traceability.md)

## Related architecture documents

[Dataset and lineage](../data-model-and-contracts.md#dataset-and-lineage) · [Ingestion and adapter design](../ingestion-and-adapter-design.md#adapter-interface-and-flow) · [Inferred type ownership](../ingestion-and-adapter-design.md#inferred-type-ownership)

## Implementation validation requirements

M-02 is resolved by [decision 26](../../requirements/open-decisions.md#m-02-resolution). Verify blank versus header-only handling and reliable cache detection under R02. Verify worksheet selection, configured parsing, original value fidelity, collision-safe names, malformed input rejection and repeatable provenance across inputs and consumers.

## Conditions for revisiting

A new source type needs evidence the current dataset contract cannot express without changing approved semantics.
