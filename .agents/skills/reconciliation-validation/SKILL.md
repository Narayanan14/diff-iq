---
name: reconciliation-validation
description: Independently validate DiffIQ reconciliation results. Use for matching, outcome accounting, conversion errors, metrics, acceptance verdicts, or dashboard and export discrepancies.
---

# Validate reconciliation correctness

Identify the mode, inputs, effective configuration and processing stages under review. Read [AGENTS.md](../../../AGENTS.md), [R11 and its worked example](../../../docs/requirements/R11-reconciliation-engine.md#worked-reconciliation), [product decisions 17–20 for H-01 through H-04](../../../docs/requirements/open-decisions.md#resolved-decisions), the [engine design](../../../docs/architecture/reconciliation-engine-design.md), and [metric contracts](../../../docs/architecture/result-and-metrics-design.md).

1. Construct a synthetic case with independent expected outcomes for the reported issue, plus a boundary or competing-rule case where useful. Verify preliminary and data-dependent validation. Pin both input versions and the effective configuration when comparing outcomes.
2. Trace original IDs and values through preprocessing. Check one primary outcome per original on completed runs, secondary diagnostic overlap separately, and conservation of eligible and excluded populations. Include invalid keys, duplicate exclusions or unresolved groups, ordinary conversion failures and failures of matching keys, signatures, or deduplication inputs as applicable.
3. Verify the applicable strategy. In keyed cases check permitted pairing and identical-first attribution. In positional cases check order, trailing records and preserved alignment. In keyless cases check exact-first occurrence attribution, tie order and surplus counts without fabricated pairs. For applicable cell outcomes, check conversion and null precedence, exact and rule-based cases, and independent rounded equality and unrounded tolerance operands.
4. Recompute applicable counts and rates by hand, including each denominator, defined zero, undefined and inapplicable states. Check the acceptance verdict independently of execution status. Apply the M-01 gate if unresolved metric or acceptance policy would determine the expected outcome.
5. Compare independently expected values with the authoritative result and its dashboard, investigation and export projections where available. Trace a disagreement to the earliest supported stage. Label static findings and missing runtime capabilities explicitly.

Report mode and scenario, expected and actual outcomes, invariants and IDs, severity and impact, suspected stage, recommended correction and verification limits. Escalate ambiguous semantics to the product owner. Corrections require an authorized implementation task.
