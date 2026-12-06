---
name: test-generation
description: Create automated tests for approved DiffIQ behavior. Use for acceptance coverage, boundary and failure cases, property-based checks, or confirmed defect regressions.
---

# Generate requirement-driven tests

Start with the requested behavior, its [specification and acceptance IDs](../../../docs/requirements/traceability-matrix.md), [AGENTS.md](../../../AGENTS.md), and the [testing strategy](../../../docs/architecture/testing-strategy.md). Inspect the relevant design, repository test layout, fixtures, and available tooling.

1. Map scenarios to the owning boundary and choose unit, integration, UI, security, export, or property checks according to where failures are observable. Include success, negative, boundary, and failure paths. For a confirmed defect, reproduce the failure at its supported entry point where practical.
2. Build deterministic synthetic fixtures. Derive expected results from the approved rules using hand calculations or an independent oracle. In reconciliation examples, list the original records, expected primary dispositions, applicable units and denominators before comparing with runtime output. Keep confidential and production data out of fixtures.
3. Apply [metamorphic preconditions](../../../docs/architecture/testing-strategy.md#property-based-and-metamorphic-checks). Relative tolerance uses the source denominator, so swapping sides may change results. Permute rows for an invariance check only when the configured deduplication and attribution policies allow it. Distinguish keyless aggregate counts from tie-dependent contributor identities.
4. Implement and run focused and relevant existing tests using initialized tools. Preserve assertions and report real failures. A missing tool, unimplemented prerequisite, or unresolved expected behavior becomes a coverage gap. Escalate unresolved product semantics before encoding an expectation.

Return scenarios and IDs, fixtures and independently derived expectations, files, commands, actual results, and remaining coverage gaps. Claim coverage only to the extent demonstrated by the executed checks.
