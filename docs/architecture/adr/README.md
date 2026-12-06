# Architecture decision records

These records consolidate the approved logical architecture from Batches 1–4. Product approvals remain in the [requirements decision log](../../requirements/open-decisions.md#resolved-decisions). Each ADR identifies alternatives documented in the baseline or comparisons identified during consolidation. Physical choices and validation requirements remain open where recorded. See [architecture traceability](../requirements-architecture-traceability.md) and [implementation readiness](../implementation-readiness.md).

| ADR | Decision | Status |
| --- | --- | --- |
| [ADR-0001](adr-0001-modular-monolith.md) | Single modular monolith and headless core | Accepted logical design |
| [ADR-0002](adr-0002-columnar-and-structured-models.md) | Polars data processing and Pydantic contracts | Accepted logical design |
| [ADR-0003](adr-0003-dataset-adapters-and-lineage.md) | Source-independent datasets and original lineage | Accepted logical design |
| [ADR-0004](adr-0004-reconciliation-pipeline-and-strategies.md) | Staged reconciliation and mode-specific strategies | Accepted logical design |
| [ADR-0005](adr-0005-authoritative-hybrid-result.md) | Authoritative hybrid result and shared queries | Accepted logical design |
| [ADR-0006](adr-0006-session-owned-state.md) | Session ownership, retention and explicit clearing | Accepted logical design |
| [ADR-0007](adr-0007-result-scoped-exports.md) | Result-scoped export orchestration | Accepted logical design |
| [ADR-0008](adr-0008-declarative-configuration.md) | Versioned declarative JSON and immutable execution settings | Accepted logical design |
| [ADR-0009](adr-0009-public-and-local-privacy.md) | Privacy and security boundaries for public and local execution | Accepted logical design |
| [ADR-0010](adr-0010-verification-and-quality-gates.md) | Requirement-driven verification and GitHub Actions quality gates | Accepted logical design |
