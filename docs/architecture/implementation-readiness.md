# Implementation readiness

**Batch 5 is ready for product owner review.** Approved Batches 1–4 define one modular Python application with a headless reconciliation core, source-independent adapters, authoritative results, session ownership, and cross-cutting operating controls. Batch 5 records those decisions and checks the design against the approved requirements. [Architecture index](README.md) · [ADR index](adr/README.md) · [Architecture traceability](requirements-architecture-traceability.md)

## Readiness assessment

| Area | Assessment |
| --- | --- |
| Engineering foundation and scaffolding | Design inputs are ready for owner review. After approval, start with repository guidance and the smallest foundation that supports the first feature. |
| Feature implementation | Independent R01 selection is implemented. Streamlit selection and ingestion for both formats are implemented. Downstream acceptance and peak-resource verification remain pending. Other features can proceed within their validated dependencies and applicable decision gates. |
| Runtime validation | Pending for dependency compatibility, correctness, security, resource lifetime, capacity and hosting. |
| Product release | Readiness has not been established. Runtime, acceptance and environment evidence is still required. |

This assessment preserves the full initial release scope and its 18 requirements. The baseline contains 479 granular specifications and 68 approved product decisions. Logical coverage is established for all 18 requirements, with pending decisions recorded against the owning components. R02 has moved to In Progress. Full acceptance remains Not Tested. [Canonical traceability](../requirements/traceability-matrix.md) · [Approved product decisions](../requirements/open-decisions.md#resolved-decisions)

## Final architecture audit

### Method and scope

Compared the complete committed requirements and architecture baseline with the consolidated ADRs and requirement-by-requirement ownership mapping. For each specification group, followed functional, non-functional and business-rule obligations to the component that enforces them and the associated acceptance criteria or planned verification path. Checked that all granular identifiers remain unique and represented in the canonical matrix. For contracts crossing layers, followed inputs, outputs, references, failures and status through the consumer boundaries. Reviewed the approved examples using independent count and operand arithmetic. Inspected Mermaid nodes, edges, sequence and source dependency direction statically. Diagram rendering and application execution were outside this audit.

| Audit area | Documentation finding and evidence |
| --- | --- |
| Product scope and approval | All requirements and approved decisions are preserved. The architecture retains Excel and delimited inputs, three strategies, one result per execution, five export formats and local and public deployment design. Persistent result history, separate backend, remote processing and distributed infrastructure are outside the initial boundary. [Product overview](../requirements/product-overview.md) · [Deferred scope](../requirements/future-enhancements.md) |
| Architectural boundaries | Presentation drives service commands. Application services orchestrate the core and adapters. The headless core imports no Streamlit or concrete I/O dependencies. Polars is the sole primary dataframe engine. Adapters bind source-specific parsing to the dataset contract. Result queries and exporters read authoritative outcomes. [Source-code dependencies](system-architecture.md#source-code-dependency-direction) · [Data contracts](data-model-and-contracts.md#dataset-and-lineage) |
| Reconciliation correctness | H-01 keeps known blockers preliminary and checks data-dependent failures before matching. Schema and mapping validation govern explicit conversions; deduplication ordering and final key validation precede applicable policies. Keyed, positional and keyless strategies have distinct identity and eligibility contracts. H-02 links each original to one primary disposition with overlapping diagnostics. H-03 preserves exact-first keyless contributors and multiplicity. H-04 uses unrounded normalized operands when testing tolerance or deriving differences. Acceptance is independently evaluated over stored evidence. [Pipeline and strategy design](reconciliation-engine-design.md#processing-pipeline) · [Classification](reconciliation-engine-design.md#classification-and-eligibility) |
| Configuration, session and result | Defaults, global settings and applicable column overrides precede mandatory compatibility constraints. Portable JSON and effective run snapshots are separate. Review independent statuses and invalidation against M-04 complete stale provenance and M-06 clearing rejection. Application admission, publication, whole-result eviction, failure handling and automation of cleanup retain distinct roles. [Compatibility and invalidation](configuration-design.md#compatibility-and-execution-gates) · [Session ownership](session-and-state-management.md#session-context-and-ownership) · [Result provenance](result-and-metrics-design.md#result-provenance-and-retention) |
| Export and UI | Mode/scope matrix preserves five formats, PDF summary-only and authorized use of original values and required references. Explicit machine-readable metric states follow L-02, with retained source operands for explanations and safe output transformation only. Reviewed five steps, independent result views, stale-result messaging and M-05 controls. [Export scope](export-architecture.md#mode-format-and-scope-applicability) · [Guided workflow](ui-ux-architecture.md#guided-workflow) |
| Cross-cutting design | Reviewed threat, admission, lifecycle, test and deployment plans at their enforcing boundaries. Checks trace to requirement IDs. Local support and candidate hosted behavior preserve the same deployable boundary. CI, hosting, benchmarks and runtime safety are future verification work. [Security verification](security-and-privacy-design.md#control-verification-matrix) · [Workload strategy](performance-and-scalability-design.md#benchmark-strategy) · [Testing](testing-strategy.md#reconciliation-correctness-and-independent-fixtures) · [Deployment readiness](deployment-architecture.md#operational-readiness) |

### Worked consistency checks

| Existing example | Independent check |
| --- | --- |
| [Paired worked reconciliation](../requirements/R11-reconciliation-engine.md#worked-reconciliation) | 9,000 exact plus 300 rule-based pairs produce 9,300 matches. The 9,500 compared pairs and 540 side-only units give 10,040 overall units and 92.63% overall agreement. The eligible totals plus the applicable preprocessing removals and exclusions recover 10,000 and 9,800 originals. |
| [Overlapping conversion errors](../requirements/R11-reconciliation-engine.md#stage-based-outcomes-with-overlapping-conversion-errors) | Two exact pairs plus a retained error pair make three compared pairs. Adding one source-only record gives four overall units and 50% agreement. The invalid key remains excluded and both secondary errors add zero primary records. |
| [Exact-first keyless attribution](../requirements/R11-reconciliation-engine.md#exact-first-keyless-occurrence-attribution) | The apple group yields one exact and one rule-based match with one source surplus. Banana adds a rule-based match. With Orange and Grapes as the other surpluses, the three matches and three side-only occurrences give 50% agreement and no paired metrics. |
| [Independent rounding and tolerance](../requirements/R10-comparison-rules-and-tolerances.md#independent-rounding-and-absolute-tolerance) | The unrounded difference between 100.004 and 100.013 is 0.009. With different rounded values, the 0.009 threshold matches and 0.005 fails. The third approved row retains its rounded outcome. The example illustrates Decision 20. Decision 59 defines the supported rounding conventions. |
| [Empty comparison population](../requirements/R11-reconciliation-engine.md#empty-comparison-population) | Zero overall units leave the in-scope overall agreement undefined and prevent Strict acceptance from passing. Mode-inapplicable metrics remain distinct. |

### Findings and corrections

Two Low findings were corrected. The audit identified no new Critical, High or Medium finding. The inherited decision gates and technical risks below still apply.

| Finding | Severity | Affected design and requirement | Description and implementation impact | Resolution and stage | Owner approval |
| --- | --- | --- | --- | --- | --- |
| ARCH-AUD-01 | Low | Session and state management, R11-FR-001 and R18-FR-006 | The interaction sequence referred to pinned prerequisites before the attempt acquired its input versions. A reader could re-use checks made against a replaced input. | Corrected in Batch 5. The diagram checks known blockers first, then verifies applicability after claiming the attempt and pinning inputs and settings. | No product change |
| ARCH-AUD-02 | Low | Reconciliation engine design, R07-FR-002–003 and R07-AC-002–003 | Setup displayed key suggestions but the core contract did not explicitly name the owner of advisory recommendations and statistics. | Corrected in Batch 5. Core key analysis produces read-only two-sided evidence through the validation service. Selection remains explicit. Decision 49 resolves populations and the stage boundary. Algorithm tuning remains technical. | No product change |

## Mandatory implementation gates

| Finding | Gate | Required decision or evidence |
| --- | --- | --- |
| M-02 | **Resolved** | [Decision 26](../requirements/open-decisions.md#m-02-resolution) records product-owner approval. Headless fixtures exercise cache detection, native/display fidelity and delimited locators. Browser and integrated verification remain pending. |
| M-03 | **Before configuration implementation — satisfied** | Product-owner approval of [Decisions 46–48](../requirements/open-decisions.md#m-03-resolution) resolves all three cases. Define and run acceptance fixtures when R15 implements the approved import behavior. |
| M-01 | Resolved by [Decision 64](../requirements/open-decisions.md#decision-64--column-outcomes-and-configurable-acceptance). | Verify column denominators and configurable acceptance with independently calculated oracles. |
| M-04, M-06, L-02 | Approved and incorporated into logical design | Verify latest complete result retention and provenance, both explicit-clear boundaries and active ownership, and format-specific encoding of explicit metric states. |
| M-05, M-07 | Addressed in design | Verify control discoverability and accessibility. Exercise schema inference without the profiling screen and the authoritative metrics-to-acceptance handoff. |

The [decision log](../requirements/open-decisions.md) also tracks open settings and technical details such as the rounding convention, thresholds and case-specific rules. Where an implementation choice changes approved outputs or user-visible behavior, bring it to the product owner before fixing the contract in code.

## Recommended implementation dependency order

1. After owner review, begin with repository guidance and minimal engineering foundation. Verify locked Python 3.12 dependencies and establish module boundaries, synthetic fixture conventions and planned quality checks as implementation starts.
2. Implement **R01 Data Source Selection** first. Start with input selection, independent settings, worksheet selection flow and valid transitions. Keep the dataset management and adapter seams explicit. Apply decision 26 in future R02 work. Verify R01 ingestion integration after R02 is available.
3. Establish versioned dataset lineage and schema/profile evidence before the setup and reconciliation pipeline. Use schema, mapping, key and duplicate prerequisites to sequence mode and preparation work. Build on the approved [M-03 resolution](../requirements/open-decisions.md#m-03-resolution).
4. Assemble canonical outcomes and result publication, applying Decision 64 to metrics and configurable acceptance. Make dashboard, investigation and export consume result-scoped data. Integrate secure and resource-aware adapters and the remaining UI surfaces without changing release scope.
5. Accumulate executed requirement and lifecycle evidence as features land. Run the release gates on the actual candidate before claiming hosted or local release readiness.

This order describes dependency edges and a recommended entry point. The approved requirements remain the implementation scope.

## Remaining release roadmap

| Order | Work | Exit focus |
| --- | --- | --- |
| 1 | R14 — Export and Reporting | Functional adapters, shared scope and provenance, initial resource and security controls, and export acceptance. [R14 common foundation and remaining checkpoints](export-architecture.md#common-export-foundation) |
| 2 | R15 — Configuration Persistence | Versioned reusable reconciliation configuration, compatibility and confirmed application. R14 reads the applied result snapshot independently of R15 import. |
| 3 | R18 — UI/UX Design | Application-wide UI, UX, branding and interaction consistency, including export and configuration. |
| 4 | R16 — Performance and Scalability | Measure the final workflow, optimize indicated bottlenecks and qualify runtime capacity. Configured upload byte limits and provisional report limits are distinct from measured supported workloads. |
| 5 | R17 — Security and Data Privacy | Verify and harden the complete application, including export serialization, delivery, authorization, isolation, cleanup and failure paths. |
| 6 | Release readiness | Integrated regression, deployment qualification and release verification on the candidate revision. |

[Decision 68](../requirements/open-decisions.md#decision-68--remaining-release-sequence) sets this order. R14 delivers functional safeguards before comprehensive R16 and R17 qualification.

The [Export & Reporting workflow](reporting-workflow.md) integrates all five report writers with the shared export service. See the [R14 integrated evidence](../requirements/traceability-matrix.md#r14-integrated-workflow-evidence) for verification and remaining acceptance. The measured Excel, CSV, JSON and HTML capacity conditions carry forward to R16. Hosted session and security qualification carries forward to R17. [Writer measurements and limits](report-writer-formats.md)

## Technical risks and runtime validation

| Responsibility | Validation requirement |
| --- | --- |
| Core and result model | Select decimal representation, precision and rounding with approved semantics. Validate type conversions, signature collision behavior, stable order and key statistics, outcome encoding and independent acceptance. Compare pinned input references with result-owned evidence for completeness and peak memory. |
| Application and resource management | Validate admission estimates, concurrent sessions, stale publication and eviction, enforceable time limits, optional cooperative cancellation and abandonment cleanup. Provisional limits and target timings require measurement. |
| Ingestion and configuration adapters | Validate approved parsing behavior, workbook controls, metadata fidelity, safe configuration schema/migrations and limits after applicable decisions. |
| Export and presentation | Verify deterministic full scopes and mandatory provenance, format-specific explicit metric encoding and safety transformations. Validate selection, investigation, keyboard and responsive controls in the supported runtime. |
| Engineering quality and deployment | Check locked dependency and framework compatibility, CI gate effectiveness, reproducible workload results, HTTPS and effective privacy settings, provider capacity and rollback on the candidate revision. Treat Community Cloud as proposed until its controls and workload feasibility are demonstrated. |

[Security control verification](security-and-privacy-design.md#control-verification-matrix) · [Provisional resource targets](performance-and-scalability-design.md#workload-scope-and-provisional-targets) · [Test traceability](testing-strategy.md#requirement-to-test-traceability) · [Operational readiness](deployment-architecture.md#operational-readiness)

## R02 decision and technical follow-through

Decisions 27–41 record the approved R02 policies. R02 is **In Progress** with browser and automated evidence for both formats. Full acceptance remains **Not Tested**. M-02 stays resolved under decision 26. Decision 64 resolves M-01. The R12 metric, acceptance and dashboard increments have [scoped verification](../requirements/traceability-matrix.md#r12-dashboard-and-acceptance-evidence). Complete R13 drill-down and R14 parity later. Decisions 46–48 resolve M-03.

| Finding | Product disposition | Pending implementation or verification |
| --- | --- | --- |
| F1 — Formula-cache evidence | Decisions 26 and 30 retain the missing-cache blocker and reject indeterminate required interpretation. | Headless tests cover cached, empty, missing and indeterminate cases. Independently generated workbooks exercise representative Excel cache and formula conventions. Broader producer and UI verification remain pending. |
| F2 — Excel value meaning | Decisions 27–30, 38 and 41 settle native values, errors including typed headers, merges, qualified formulas and downstream classification. | Headless verification covers exact numeric lexical evidence, typed cells, dates, epoch and style metadata. Broader producer and peak-resource verification remain pending. Escalate any active-operation scenario that existing rules do not resolve, including exact-record deduplication or ordering cases outside established failure policy. |
| F3 — Reader handoff, strict parsing and admission | Approved policy defines the required behavior. | Headless tests cover delimited grammar and width, owner-checked uploads and stale-completion fencing. Headless Excel checks verify Strict and Transitional worksheet identity and bounded reads of actual coordinates, worksheet and supporting parts. |
| F4 — Encoding and dialect | Decisions 31–34 settle curated encodings, BOM rules, ambiguity/manual behavior, grammar and empty fields. | R01 now admits the tested non-ASCII BOM-less UTF-16/32 candidates while retaining known binary checks. Headless tests cover strict decoding, ambiguity, overrides, and field fidelity. Verify the eventual end-to-end controls and resource capacity. |
| F5 — Trigger, effective scope and locators | Decisions 35–37 settle explicit application, positional order and original/ingested lineage. | Headless tests cover revision fencing, retries, state and delimited line ranges. The original upload basename is session-scoped and separate from the sanitized display name. Excel tests confirm worksheet row and cell locators. Verify user-facing rendering and later result provenance. Structural failures that prevent locating records always block. Decisions 36 and 39 govern position and the physically blank record exception. |
| F6 — Units and capacity | Existing R01 50 MiB / 100 MiB byte ceilings are documented separately from the R16 proposed MB figures. | Reconcile terminology when settings are consolidated. Verify actual caps, peak re-ingestion resources and concurrency. Hosted capacity remains unverified. |

Implementation order after authorization: qualify workbook caches/namespaces and delimited grammar with independent fixtures, establish side-local contracts and ownership, update R01 admission with R02 encoding integration, implement bounded format adapters, then wire explicit Data Sources actions and verify R01/R02 integration. R03 and downstream error handling remain separate requirement work. [Approved R02 decisions](../requirements/open-decisions.md#r02-product-decision-resolution)

### R03 entry conditions

The Data Sources step publishes stable, versioned datasets through the existing ingestion service. R03 can consume those originals and surface the accepted parsing outcome in preview and profiling. Keep the remaining [R01 acceptance](../requirements/traceability-matrix.md#r01-selection-evidence) and [R02 acceptance](../requirements/traceability-matrix.md#r02-integrated-acceptance) obligations open for the applicable preview, mapping, reconciliation and resource verification stages.

R03 provides session-owned preview and profiling with Decisions 42–45. Execution and configured comparison-type acceptance remain downstream. Local synthetic qualification does not establish hosted capacity. [R03 evidence](../requirements/traceability-matrix.md#r03-preview-and-profiling-evidence)
