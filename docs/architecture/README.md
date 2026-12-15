# DiffIQ architecture

Approved Batches 1 and 2 establish the layered modular monolith, technology baseline and logical core design for a single Python deployable. Batch 3 specifies the application and presentation design and incorporates approved latest-result retention. Batch 4 defines cross-cutting security, performance, testing and deployment architecture. Batch 5 consolidates approved decisions, traceability and implementation readiness. Package structure remains a logical target. Public hosting remains a proposal pending validation.

## Approved requirements baseline

The consolidated audit cleared the baseline for architecture. It contains 18 high-level requirements and 479 granular entries (170 functional requirements, 21 non-functional requirements, 106 business rules, and 182 acceptance criteria). The 68 resolved product decisions include M-04 latest-result retention, M-06 active-operation clearing and L-02 explicit metric states. Independent R01 selection has executed evidence. R02 Excel and delimited ingestion has headless and Streamlit evidence. R03 preview and detailed profiling are implemented with scoped verification. R04 has verified mode selection and preliminary diagnostics. R05 reports both schemas and applies an initial policy check. R06 mappings and R07 key selection and original diagnostics are implemented. Full mode execution remains downstream. Full downstream acceptance and resource verification remain pending. [Requirements index and audit status](../requirements/README.md#consolidated-audit-status) · [Product overview](../requirements/product-overview.md) · [Traceability matrix](../requirements/traceability-matrix.md) · [Resolved decisions](../requirements/open-decisions.md#resolved-decisions)

## Available architecture documents

| Batch | Document | Coverage |
| --- | --- | --- |
| 1 (approved) | [System architecture](system-architecture.md) | Layers, workflows, dependency directions, and release boundaries |
| 1 (approved) | [Technology stack](technology-stack.md) | Approved tools, deployment proposal, and validation work |
| 1 (approved) | [Project structure](project-structure.md) | Proposed repository layout and module ownership |
| 2 (approved) | [Data model and contracts](data-model-and-contracts.md) | Dataset versions, lineage, configuration, validation and execution contracts |
| 2 (approved) | [Ingestion and adapter design](ingestion-and-adapter-design.md) | Source adapters, profiling and inferred-type ownership |
| 2 (approved) | [Reconciliation engine design](reconciliation-engine-design.md) | Stage gates, mode strategies, classification, and acceptance evaluation |
| 2 (approved) | [Result and metrics design](result-and-metrics-design.md) | Authoritative result, metrics, provenance, latest-result retention and querying |
| 3 (approved) | [Configuration design](configuration-design.md) | Configuration lifecycle, compatibility, serialization and invalidation |
| 3 (approved) | [Session and state management](session-and-state-management.md) | Session ownership, independent statuses, retention and clearing options |
| 3 (approved) | [Export architecture](export-architecture.md) | Result-scoped export, traceability and format and mode applicability |
| 3 (approved) | [UI and UX architecture](ui-ux-architecture.md) | Guided workflow, independent result views, stale results and control placement |
| 4 (approved) | [Security and privacy design](security-and-privacy-design.md) | Threat boundaries, control responsibilities and verification mapping |
| 4 (approved) | [Performance and scalability design](performance-and-scalability-design.md) | Resource admission, columnar processing, provisional limits and benchmark plan |
| 4 (approved) | [Testing strategy](testing-strategy.md) | Requirements traceability, correctness invariants, fixtures and quality gates |
| 4 (approved) | [Deployment architecture](deployment-architecture.md) | Local and proposed hosted topology, delivery workflow and readiness gates |
| 5 | [Architecture decision records](adr/README.md) | Ten records of approved logical decisions, trade-offs and implementation validation |
| 5 | [Requirements-to-architecture traceability](requirements-architecture-traceability.md) | Logical ownership and verification paths for all 18 requirements |
| 5 | [Implementation readiness](implementation-readiness.md) | Final audit, findings and corrections, mandatory gates and development entry point |

Batch 5 is ready for product owner review. Its audit found two Low documentation issues, both corrected. No new Critical, High or Medium finding was identified. [Audit findings](implementation-readiness.md#findings-and-corrections)

## Planned subsequent work

After product owner approval, begin with repository guidance and engineering foundation. R01 selection is implemented. [Decision 26](../requirements/open-decisions.md#m-02-resolution) closes the M-02 product gate, [Decisions 46–48](../requirements/open-decisions.md#m-03-resolution) satisfy the M-03 configuration gate, and [Decision 64](../requirements/open-decisions.md#decision-64--column-outcomes-and-configurable-acceptance) resolves M-01. The readiness assessment distinguishes approved logical design from unresolved product decisions and the technical evidence required for release. [Mandatory implementation gates](implementation-readiness.md#mandatory-implementation-gates) · [Technical validation](implementation-readiness.md#technical-risks-and-runtime-validation)

## Deferred audit findings

| Finding | Current disposition | Designated resolution stage |
| --- | --- | --- |
| M-01 (R11–R14) | Resolved by [Decision 64](../requirements/open-decisions.md#decision-64--column-outcomes-and-configurable-acceptance). | Verify column denominators and configurable verdicts during implementation. |
| M-02 (R02, R09, R11, R17) | Resolved by explicit product-owner approval in decision 26. | R02 must verify reliable cache detection during implementation |
| M-03 (R01, R04, R15, R18) | Resolved by Decisions 46–48. R15 import and compatibility verification remain pending. | Before configuration implementation |
| M-04 (R02, R11, R14, R16, R18) | Resolved in logical design and approved product policy. Retain the latest successful result within the active session, subject to resources, and bind it to its own evidence. Physical storage, thresholds and eviction implementation require validation. [Provenance and retention](result-and-metrics-design.md#result-provenance-and-retention) | Architecture and result storage design |
| M-05 (R10, R12, R17, R18) | Addressed in the UI design. Place acceptance thresholds in Review and Validation, ANY/ALL beside applicable numeric tolerances, and raw CSV opt-in with its warning in CSV settings. Validate discoverability during implementation. | UI design |
| M-06 (R16–R18) | Approved and incorporated. Disable explicit clearing in the UI and reject it at the application boundary during active reconciliation or export generation. | Session lifecycle design |
| M-07 (R03, R05, R11, R12) | Addressed in Batch 2 logical design. Core schema analysis owns inferred-type evidence independently of optional profiling. The core acceptance evaluator consumes authoritative metrics and quality evidence before publication. [Type ownership](ingestion-and-adapter-design.md#inferred-type-ownership) · [Acceptance handoff](reconciliation-engine-design.md#acceptance-evaluation) | Architecture |
| L-02 (R14) | Approved and incorporated. Each in-scope machine-readable metric explicitly carries DEFINED, UNDEFINED or NOT_APPLICABLE. Physical encoding remains subject to validation. | Export design |

The requirements decision log remains the baseline record of the audit and its designated stages. [Audit decision log](../requirements/open-decisions.md#open-audit-findings)

[Remaining release roadmap](implementation-readiness.md#remaining-release-roadmap) · [R14 design readiness](export-architecture.md#design-readiness)
