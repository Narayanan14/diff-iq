# ADR-0008 — Versioned declarative JSON and immutable execution settings

**ADR identifier.** ADR-0008

**Status.** Accepted at the logical design level in the approved architecture baseline. Implementation verification is pending.

## Context

Users reuse settings across inputs while runs and retained results need stable effective values.

## Decision

Persist allowlisted versioned declarative settings as JSON via an adapter. Separate active edits, validated effective settings, portable files, view preferences and the immutable execution snapshot. Resolve product defaults, global settings and applicable overrides, and reject incompatible mandatory constraints.

## Alternatives considered

Permanent configuration libraries and executables are excluded by the approved baseline. Automatic rewriting of incompatible settings is a consolidation comparison rejected by the existing compatibility design. Physical schema/migration strategies remain open.

## Decision rationale

Portability and stable execution evidence can coexist without server-side configuration persistence or implicit changes to reconciliation rules.

## Consequences

Import with confirmation where applicable. Explicit application of changed parsing settings reparses only affected inputs under R02. Structure, semantic checks, compatibility statuses and preparation remain distinct. Portable files exclude result and sensitive data.

## Trade-offs

Version compatibility requires explicit supported migrations and bounded validation. Reusing settings on changed data may require corrections and a new run.

## Related requirements

R04, R06, R09, R10, R11, R15, R17, R18. [Approved requirements index](../../requirements/README.md#documented-specifications) · [Requirements-to-architecture traceability](../requirements-architecture-traceability.md)

## Related architecture documents

[Configuration layers](../configuration-design.md#layers-and-ownership) · [Compatibility gates](../configuration-design.md#compatibility-and-execution-gates) · [Invalidation matrix](../configuration-design.md#invalidation-matrix)

## Implementation validation requirements

[Decisions 46–48](../../requirements/open-decisions.md#m-03-resolution) satisfy the M-03 gate before configuration implementation. Verify both import workflows, round trips, precedence, incompatible constraints, migration limits, reparsing and snapshot isolation.

## Conditions for revisiting

Approved settings require a backward compatibility strategy the selected representation cannot safely offer.
