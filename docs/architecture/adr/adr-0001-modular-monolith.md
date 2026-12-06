# ADR-0001 — Single modular monolith and headless core

**ADR identifier.** ADR-0001

**Status.** Accepted at the logical design level in the approved architecture baseline. Implementation verification is pending.

## Context

One Python deployment must support the guided Streamlit workflow and independently verifiable reconciliation.

## Decision

Keep presentation, application orchestration, headless core and infrastructure adapters as distinct modules within one deployable. Compose concrete adapters at the entry point. Application services invoke the core and adapters through contracts. Core code does not import Streamlit or concrete I/O adapters.

## Alternatives considered

The approved scope defers separate services, permanent persistence and distributed processing. For this consolidation, embedding reconciliation in Streamlit callbacks is a contrasting design with no recorded historical consideration.

## Decision rationale

The headless core can be tested independently. In-process orchestration and deployment constrain operational work while the workloads and contracts are still being validated.

## Consequences

A local or hosted instance has one application boundary. A service split and independent scaling would require future architecture and product review.

## Trade-offs

Shared process resources and a common failure boundary make admission, session isolation and clean shutdown important.

## Related requirements

R11, R16, R17, R18. [Approved requirements index](../../requirements/README.md#documented-specifications) · [Requirements-to-architecture traceability](../requirements-architecture-traceability.md)

## Related architecture documents

[System architecture](../system-architecture.md#source-code-dependency-direction) · [Project structure](../project-structure.md#dependency-rules) · [Deployment](../deployment-architecture.md#deployment-topology)

## Implementation validation requirements

Verify imports, headless execution, local startup, concurrent isolation and repeatable build and smoke checks.

## Conditions for revisiting

Measured needs for independent scaling or stronger fault isolation that the accepted one-process boundary cannot meet.
