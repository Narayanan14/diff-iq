# ADR-0007 — Result-scoped export orchestration

**ADR identifier.** ADR-0007

**Status.** Accepted. The common service, production adapters and Streamlit workflow have [scoped verification](../../requirements/traceability-matrix.md#r14-integrated-workflow-evidence).

## Context

Reports need consistent authoritative findings across eligible modes, scopes and output formats.

## Decision

An application export service authorizes a completed result and gives a format adapter a bounded read-only projection. Keep full filtered scope, mandatory detailed lineage, format restrictions and security. Decision 23 preserves explicit DEFINED, UNDEFINED and NOT_APPLICABLE for selected machine-readable metrics.

## Alternatives considered

L-02 considered omission versus explicit inclusion of in-scope mode-inapplicable metrics. Decision 23 approved explicit status. [Decision 67](../../requirements/open-decisions.md#decision-67--r14-export-and-reporting) defines the product contract. Format schemas, incremental writers and owner-checked delivery remain implementation conditions.

## Decision rationale

Result-scoped reads preserve stored evidence and avoid recomputing canonical metrics or matching. Format adapters can enforce format and output safety independently.

## Consequences

Excel, CSV, JSON, PDF and standalone HTML follow approved applicability. PDF remains summary-only. A failed export leaves the authoritative result intact. Retain one latest successful bundle per session and invalidate it when its result is replaced, cleared or evicted. Publication and download both check result ownership.

## Trade-offs

Rendering and temporary artifacts may require substantial memory and disk. Safety escaping changes output representation only, and explicit status needs a validated encoding in each applicable format.

## Related requirements

R10, R11, R13, R14, R16, R17. [Approved requirements index](../../requirements/README.md#documented-specifications) · [Requirements-to-architecture traceability](../requirements-architecture-traceability.md)

## Related architecture documents

[Export orchestration](../export-architecture.md#orchestration-and-adapter-contract) · [Scope matrix](../export-architecture.md#mode-format-and-scope-applicability) · [Metric states](../export-architecture.md#undefined-metrics-and-l-02)

## Implementation validation requirements

Verify complete, filtered and stale exports, original references, format limits, safe rendering and explicit metric states. Validate format-specific encodings and artifact budgets.

## Conditions for revisiting

Approved report scope changes or the output budgets require revising how a complete artifact can be generated.
