# ADR-0010 — Requirement-driven verification and GitHub Actions quality gates

**ADR identifier.** ADR-0010

**Status.** Accepted at the logical design level in the approved architecture baseline. Implementation verification is pending.

## Context

Correctness and release claims need traceable evidence for a modular monolith with mode-specific behavior.

## Decision

Use approved test tooling and requirement-to-test traceability, headless invariant tests with independent fixture oracles, application and format integration checks, and synthetic security/resource scenarios. Use GitHub Actions as the planned quality gate with format, lint, type, test, dependency, secret and documentation checks. Separate costly workloads and hosted readiness checks.

## Alternatives considered

Batch 4 distinguishes required routine CI checks from scheduled or manual benchmark and release checks. No numerical coverage threshold, paid branch controls or specific hosted workflow was approved.

## Decision rationale

Fast repeatable checks protect ordinary changes and separate semantic correctness from performance and deployment feasibility.

## Consequences

Review traces criterion to test and evidence. Acceptance depends on executed checks against the candidate and environment. No workflows were created by this consolidation.

## Trade-offs

Routine checks cannot establish runtime performance or hosting guarantees. Provisional thresholds depend on workload and available resources. Framework, dependency tooling and gate details require validation.

## Related requirements

R11, R14, R16, R17, R18. [Approved requirements index](../../requirements/README.md#documented-specifications) · [Requirements-to-architecture traceability](../requirements-architecture-traceability.md)

## Related architecture documents

[Testing layers](../testing-strategy.md#testing-layers) · [Verification invariants](../testing-strategy.md#reconciliation-correctness-and-independent-fixtures) · [Quality gates](../testing-strategy.md#proposed-quality-gates) · [Delivery workflow](../deployment-architecture.md#delivery-workflow)

## Implementation validation requirements

Verify Python 3.12 lock compatibility, CI on a candidate revision, check applicability, run synthetic smoke and reproducible benchmark lanes, and record runtime evidence separately.

## Conditions for revisiting

Measured CI cost or compatibility shows the planned gate split cannot provide reliable feedback without a delivery design change.
