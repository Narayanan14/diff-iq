---
name: documentation-sync
description: Synchronize DiffIQ requirement status, acceptance evidence, architecture, setup, or user documentation with an identified implementation change.
---

# Synchronize DiffIQ documentation

Identify the change and revision under review. Use [AGENTS.md](../../../AGENTS.md), the [requirements matrix](../../../docs/requirements/traceability-matrix.md), and [architecture traceability](../../../docs/architecture/requirements-architecture-traceability.md) to find the affected owners and sources.

1. Inspect the actual code diff, relevant executed test results, and applicable specification IDs. Use documentation for proposed behavior only with its proposal status intact. Identify affected architecture or ADRs, configuration, interfaces, user behavior, setup, and known limits.
2. Update the owning documentation and link related sources. Use concrete implementation evidence for implemented scope and executed acceptance evidence for test status. Record partial coverage by identifier and scope. Leave a requirement incomplete when approved scope remains outstanding.
3. Preserve approved meanings, IDs and decision history. If observed behavior conflicts with approved requirements or ADRs, document the gap for the product owner without silently changing the contract. Keep private paths and sensitive data out of public docs and keep public documentation focused on the product.
4. Check affected links and anchors, cross-document statuses, and the final diff. Confirm each status change has evidence and each new reference resolves.

Return documents and IDs changed, previous and new implementation and verification statuses, supporting revision and test evidence, link-check results, and remaining gaps.
