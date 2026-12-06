---
name: code-review
description: Review a DiffIQ diff, proposed fix, or completed implementation for actionable defects, regressions, architecture, security, and performance risks. Findings-first and read-only by default.
---

# Review DiffIQ changes

Establish the change range, requested review scope and base revision. Read [AGENTS.md](../../../AGENTS.md) and trace the diff and affected callers to the applicable [requirements](../../../docs/requirements/README.md) and [architecture owners](../../../docs/architecture/requirements-architecture-traceability.md).

1. Reconstruct expected behavior at the affected entry points. Follow changed dependencies and data paths, including error, retry, concurrent and partial-failure states as applicable. Inspect surrounding implementation and tests for regressions affecting existing callers and data.
2. Check architectural boundaries, original and result integrity, trust boundaries, isolation, cleanup and resource ownership. Compare performance changes with [processing and workload design](../../../docs/architecture/performance-and-scalability-design.md). Check tests for independent expectations and meaningful failure cases, and documentation for traceability or public contract changes.
3. Run relevant available verification when useful and authorized. Record commands and outcomes. Keep the reviewed files read-only unless the task also authorizes changes.
4. Lead with actionable findings sorted Critical, High, Medium, Low, following the [architecture audit severity convention](../../../docs/architecture/implementation-readiness.md#findings-and-corrections). Rank by evidenced impact and exposure, prioritizing correctness, security, integrity and regressions. Give file and line, expected and actual or potential behavior, triggering conditions, impact, supporting evidence and recommended resolution.

If there are no actionable findings, say so and report the checks, residual risks, review limits, and overall assessment. Surface a disputed product contract for clarification rather than treating an assumption as a defect.
