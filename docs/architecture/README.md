# DiffIQ architecture

Approved Batches 1 and 2 establish the layered modular monolith, technology baseline and logical core design for a single Python deployable. Batch 3 specifies the application and presentation design and incorporates approved latest-result retention. Batch 4 defines cross-cutting security, performance, testing and deployment architecture. Package structure remains a logical target. Public hosting remains a proposal pending validation.

## Approved requirements baseline

The consolidated audit cleared the baseline for architecture. It contains 18 high-level requirements and 471 granular entries (167 functional requirements, 21 non-functional requirements, 106 business rules, and 177 acceptance criteria). The 23 resolved product decisions include M-04 latest-result retention, M-06 active-operation clearing and L-02 explicit metric states. Application implementation remains Not Started and verification remains Not Tested. [Requirements index and audit status](../requirements/README.md#consolidated-audit-status) · [Product overview](../requirements/product-overview.md) · [Traceability matrix](../requirements/traceability-matrix.md) · [Resolved decisions](../requirements/open-decisions.md#resolved-decisions)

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
| 4 | [Security and privacy design](security-and-privacy-design.md) | Threat boundaries, control responsibilities and verification mapping |
| 4 | [Performance and scalability design](performance-and-scalability-design.md) | Resource admission, columnar processing, provisional limits and benchmark plan |
| 4 | [Testing strategy](testing-strategy.md) | Requirements traceability, correctness invariants, fixtures and quality gates |
| 4 | [Deployment architecture](deployment-architecture.md) | Local and proposed hosted topology, delivery workflow and readiness gates |

Batch 4 documentation is complete and ready for product owner review.

## Planned subsequent work

Batch 5 begins after product owner review and approval. The following work remains staged by dependency and audit resolution stage.

| Stage | Planned work |
| --- | --- |
| Physical processing and result design | Validate compact outcome and diagnostic encodings, execution identifiers, signature representation, decimal representation, precision and rounding, occurrence handling and preparation reuse. Resolve M-01 before implementing metrics and configurable acceptance. Validate ownership transfer, safe eviction and the backing representation for the approved M-04 policy. |
| Ingestion and configuration design | Validate parsing semantics, workbook safety, metadata capture and compatibility. Resolve M-02 and M-03 before their respective implementations. |
| Export, session, resource, and UI design | Specify export schemas and applicability, session lifecycle and active clearing, deployment validation and benchmark workloads, and detailed interactions. Validate L-02 format encodings, M-06 active clearing guards, and M-05 control placement during implementation. |
| Subsequent decision records | Record architectural decisions after review and approval in the relevant design stage. |

Candidate physical implementations include version-pinned references or result-owned columnar evidence, guarded publication and release, and explicit metric states in structured exports. Validate race handling, session cleanup, memory thresholds, eviction notices, artifact completeness, and accessible control discovery before release. Product decisions 22 and 23 fix the logical policies. Validate clearing races, terminal-state release and explicit metric status encodings during implementation. [Session retention and clearing](session-and-state-management.md) · [Metric states](export-architecture.md#undefined-metrics-and-l-02) · [Control placement](ui-ux-architecture.md#advanced-control-discoverability--m-05)

See the [technical decision log](../requirements/open-decisions.md) for remaining questions and [future enhancements](../requirements/future-enhancements.md) for deferred release capabilities.

## Deferred audit findings

| Finding | Current disposition | Designated resolution stage |
| --- | --- | --- |
| M-01 (R11–R14) | Open. Column conversion-error denominators and configurable acceptance for undefined, omitted, or inapplicable criteria. | Before metrics and configurable acceptance implementation |
| M-02 (R02, R09, R11, R17) | Open. Zero-record and header-only ingestion, downstream missing formula-cache treatment, and reliable cache detection. | Before ingestion implementation |
| M-03 (R01, R04, R15, R18) | Open. Missing expected worksheet, changed input format, and inactive mode-specific settings in reusable configuration. | Before configuration implementation |
| M-04 (R02, R11, R14, R16, R18) | Resolved in logical design and approved product policy. Retain the latest successful result within the active session, subject to resources, and bind it to its own evidence. Physical storage, thresholds and eviction implementation require validation. [Provenance and retention](result-and-metrics-design.md#result-provenance-and-retention) | Architecture and result storage design |
| M-05 (R10, R12, R17, R18) | Addressed in the UI design. Place acceptance thresholds in Review and Validation, ANY/ALL beside applicable numeric tolerances, and raw CSV opt-in with its warning in CSV settings. Validate discoverability during implementation. | UI design |
| M-06 (R16–R18) | Approved and incorporated. Disable explicit clearing in the UI and reject it at the application boundary during active reconciliation or export generation. | Session lifecycle design |
| M-07 (R03, R05, R11, R12) | Addressed in Batch 2 logical design. Core schema analysis owns inferred-type evidence independently of optional profiling. The core acceptance evaluator consumes authoritative metrics and quality evidence before publication. [Type ownership](ingestion-and-adapter-design.md#inferred-type-ownership) · [Acceptance handoff](reconciliation-engine-design.md#acceptance-evaluation) | Architecture |
| L-02 (R14) | Approved and incorporated. Each in-scope machine-readable metric explicitly carries DEFINED, UNDEFINED or NOT_APPLICABLE. Physical encoding remains subject to validation. | Export design |

The requirements decision log remains the baseline record of the audit and its designated stages. [Audit decision log](../requirements/open-decisions.md#open-audit-findings)
