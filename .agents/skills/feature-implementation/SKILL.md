---
name: feature-implementation
description: Implement an approved DiffIQ feature, service change, or defect correction. Use when the task authorizes code changes to established product behavior.
---

# Implement approved DiffIQ behavior

Start with the authorized scope, [AGENTS.md](../../../AGENTS.md), and the applicable [requirements and acceptance criteria](../../../docs/requirements/README.md). Use the requirement-review workflow when scope or dependency order needs analysis. A separate Skill invocation is optional.

1. Inspect the current code, tests, and working tree. Trace requirement and acceptance IDs to the correct [component owners](../../../docs/architecture/requirements-architecture-traceability.md), [dependency direction](../../../docs/architecture/system-architecture.md#source-code-dependency-direction), and applicable ADRs. Choose a small change and name the test boundary that will exercise it.
2. Check the [implementation gates](../../../docs/architecture/implementation-readiness.md#mandatory-implementation-gates) before edits. M-02 precedes R02 ingestion, M-03 precedes configuration, and M-01 precedes metrics and configurable acceptance. Stop the affected portion if the owner has yet to resolve a gate or a material product or architectural choice.
3. Implement through the normal entry point. Preserve unrelated behavior and user changes. Keep Streamlit-independent processing in the core, Polars as the dataframe engine, and source-independent data contracts behind explicit application-service boundaries. Preserve originals and lineage, and route result consumers through the authoritative result. Keep additions within approved scope.
4. Add or update applicable tests and run available checks. Review the diff for correctness, resource handling, security, performance, and maintainability. Update affected documentation and traceability from actual evidence.

Report implemented scope, IDs, files, decisions, test changes, commands and results, limitations, and applicable Git status. Commit and push only with task or standing authorization.
