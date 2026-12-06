---
name: release-readiness
description: Assess a DiffIQ release candidate or deployment proposal against product acceptance, engineering quality gates, runtime evidence, and operational readiness.
---

# Assess DiffIQ release readiness

Identify the candidate SHA, proposed release scope and target environments. Read [AGENTS.md](../../../AGENTS.md), the [requirements matrix](../../../docs/requirements/traceability-matrix.md), [implementation readiness](../../../docs/architecture/implementation-readiness.md), and [deployment architecture](../../../docs/architecture/deployment-architecture.md#operational-readiness).

1. Map approved scope and acceptance criteria to evidence for the candidate. Identify unresolved defects, gated decisions, and material risks. Verify automated [quality gates](../../../docs/architecture/testing-strategy.md#proposed-quality-gates), dependency and secret scan coverage, and applicable [security controls](../../../docs/architecture/security-and-privacy-design.md#control-verification-matrix) through observed results.
2. Inspect reconciliation verification, export generation and downloads, and [benchmark evidence](../../../docs/architecture/performance-and-scalability-design.md#benchmark-strategy) for correctness, capacity and resource limits. Tie measurements to the workload and environment. Record unexecuted checks and proposed targets as such.
3. Assess supported environments with actual startup and smoke evidence, setup and user instructions, required configuration, deployment and rollback procedures, and any hosted privacy or isolation obligations. Record only executed deployment or rollback evidence.
4. For each readiness item record revision, environment, evidence, outcome and owner or next action for gaps. Track implemented, tested, verified, deployment-ready, deployed and release-ready as distinct states. Mark a required item with missing or failing evidence as unresolved.

Return the revision and scope, readiness checklist, evidence, blockers, non-blocking limits, outstanding decisions, and recommended release disposition. Explicit authorization is required to deploy, tag, publish, or release.
