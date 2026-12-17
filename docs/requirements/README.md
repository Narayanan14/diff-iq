# DiffIQ requirements

The initial release scope includes all 18 approved product requirements. All R01–R18 specifications are documented. R01–R13 have implementation increments with scoped evidence. See the matrix for remaining implementation and acceptance work.

- [Product overview](product-overview.md)
- [Requirements traceability matrix](traceability-matrix.md)
- [Open technical decisions](open-decisions.md)
- [Deferred capabilities](future-enhancements.md)

## Documented specifications

- [R01 — Data Source Selection](R01-data-source-selection.md)
- [R02 — Data Ingestion and Parsing](R02-data-ingestion-and-parsing.md)
- [R03 — Data Preview and Profiling](R03-data-preview-and-profiling.md)
- [R04 — Comparison Modes](R04-comparison-modes.md)
- [R05 — Schema Comparison](R05-schema-comparison.md)
- [R06 — Column Mapping](R06-column-mapping.md)
- [R07 — Key Selection and Validation](R07-key-selection-and-validation.md)
- [R08 — Duplicate Handling](R08-duplicate-handling.md)
- [R09 — Data Normalization](R09-data-normalization.md)
- [R10 — Comparison Rules and Tolerances](R10-comparison-rules-and-tolerances.md)
- [R11 — Reconciliation Engine](R11-reconciliation-engine.md)
- [R12 — Results Dashboard](R12-results-dashboard.md)
- [R13 — Detailed Mismatch Analysis](R13-detailed-mismatch-analysis.md)
- [R14 — Report Generation and Export](R14-report-generation-and-export.md)
- [R15 — Configuration Persistence](R15-configuration-persistence.md)
- [R16 — Performance and Scalability](R16-performance-and-scalability.md)
- [R17 — Security and Data Privacy](R17-security-and-data-privacy.md)
- [R18 — UI/UX Design](R18-ui-ux-design.md)

## Consolidated audit status

[Decision 49](open-decisions.md#decision-49--original-and-prepared-key-diagnostics) resolves R07 populations and stage boundaries. [Decisions 50–53](open-decisions.md#r08-product-decision-resolution) resolve R08 role, error, missing-key and identical-first null behavior.

The requirements audit verified all 18 specifications and their traceability. The product owner approved the resolutions of H-01 through H-04. The baseline incorporates those four resolutions and corrects the stale wording identified by L-01. Decisions 21–23 record approved latest-result retention (M-04), explicit clearing during active operations (M-06), and explicit report metric states (L-02). M-05 and M-07 are addressed at design level. Decision 26 resolves M-02. [Decision 64](open-decisions.md#decision-64--column-outcomes-and-configurable-acceptance) resolves M-01. [Decisions 46–48](open-decisions.md#m-03-resolution) resolve M-03. See the [resolved decisions](open-decisions.md#resolved-decisions) and the [remaining audit findings](open-decisions.md#open-audit-findings) for their designated resolution stages. Decisions 24 and 25 define delimited extensions and eligible worksheet visibility for R01. The approved baseline has 479 granular specifications and 68 decisions. Decisions 27–38 define R02 parsing, lifecycle, original lineage and preserved Excel errors. Decisions 39–41 address physical blank records, decoded NUL and typed Excel header errors. The matrix records R01 selection and preparation and R02 Streamlit and adapter evidence per acceptance criterion. R01 and R02 remain In Progress. Full acceptance remains Not Tested for both requirements.

## Individual specification structure

1. Requirement ID and title
2. Approval status
3. Objective
4. Scope
5. Functional requirements
6. Configuration and defaults
7. Business rules
8. Validation and error handling
9. Examples and edge cases
10. Acceptance criteria
11. Dependencies
12. Future enhancements
13. Open technical decisions

## Granular identifiers and traceability

| Identifier pattern | Entry type |
| --- | --- |
| `RXX-FR-NNN` | Functional requirement |
| `RXX-NFR-NNN` | Non-functional requirement |
| `RXX-BR-NNN` | Business rule |
| `RXX-AC-NNN` | Acceptance criterion |

Assign each entry a stable, unique ID. For example, `R08-FR-001` identifies a functional requirement under R08. Write acceptance criteria with observable outcomes that can be tested, and reference the applicable requirement and business rule IDs. Expand the traceability matrix to these granular IDs as the individual specifications are documented.

## Status terminology

- **Approved product requirement** records a product-level commitment.
- **Proposed implementation approach** records a candidate design for evaluation.
- **Proposed performance target** records a candidate metric that requires validation before it can be treated as a product commitment.
- **Open technical decision** records an unresolved question for technical design validation and implementation.
- **Explicitly deferred capability** records functionality outside the initial release scope.

Proposed approaches and unvalidated performance targets carry no product guarantees.

Decisions 46–48 satisfy the M-03 gate. R04 mode selection and preliminary compatibility have [scoped evidence](traceability-matrix.md#r04-comparison-setup-evidence). R05 schema findings and preliminary policy have [scoped evidence](traceability-matrix.md#r05-schema-comparison-evidence). Decisions 42–45 define R03 null, Excel error, distinct and duplicate statistics. R03 is Implemented with acceptance evidence and the remaining downstream assertions in the [traceability matrix](traceability-matrix.md#r03-preview-and-profiling-evidence).

[R14 design and the remaining release roadmap](../architecture/implementation-readiness.md#remaining-release-roadmap) reflect Decisions 67–68. The Export & Reporting workflow connects all five production adapters to the shared scope and artifact service. See the [R14 evidence and open conditions](traceability-matrix.md#r14-integrated-workflow-evidence).
