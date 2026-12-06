---
name: requirement-review
description: Review approved DiffIQ requirements before implementation. Use for R01–R18 scope, acceptance criteria, dependency analysis, or implementation readiness. Produces a read-only assessment.
---

# Review a DiffIQ requirement

Start with the requested requirement ID or capability and [AGENTS.md](../../../AGENTS.md). This workflow ends with a scope and verification recommendation.

1. Locate the approved specification through the [requirements index](../../../docs/requirements/README.md). Build a list of applicable FR, NFR, BR and AC identifiers from the specification and [traceability matrix](../../../docs/requirements/traceability-matrix.md). Record defaults, exceptions, acceptance observations, and explicit exclusions.
2. Check [approved product decisions](../../../docs/requirements/open-decisions.md#resolved-decisions), [architecture ownership](../../../docs/architecture/requirements-architecture-traceability.md), and the [ADRs](../../../docs/architecture/adr/README.md). For each boundary, identify the owning component, incoming prerequisites and downstream consumers. Inspect existing implementation and tests when present and compare their observed status with the matrix.
3. Apply the [mandatory implementation gates](../../../docs/architecture/implementation-readiness.md#mandatory-implementation-gates). Resolve M-02 through the product owner before R02 ingestion implementation, including dependent R01 integration. Obtain owner resolution of M-03 before configuration implementation and M-01 before metrics and configurable acceptance implementation.
4. Divide the scope by dependency order and map each applicable acceptance criterion to a concrete verification approach. Flag conflicts with citations and identify deferred decisions and unverified technical assumptions separately. Ask the product owner to resolve material contradictions or gated behavior. Continue assessing independent scope.

Return the scope, IDs, dependencies, owners, acceptance criteria and verification plan, risks, blocking decisions, proposed sequence, and readiness for each boundary. Cite the controlling source for each blocker. Keep review read-only. Implementation requires its own authorized task.
