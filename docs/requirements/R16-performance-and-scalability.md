# R16 — Performance and Scalability

## Approval status

Approved. Implementation is Not Started. Verification is Not Tested.

## Objective

Keep reconciliation responsive and resource-aware while preserving correctness, completeness, and predictable resource consumption.

## Scope

In-memory processing for the initial release, benchmark proposals, deployment-specific limits, execution and session lifecycle, and export performance.

## Functional requirements

- **R16-FR-001** — Resource checks. Validate at upload, ingestion and parsing, preparation, execution, detailed result generation, and export. Consider dataset dimensions, memory estimates, normalization complexity, and expected result size. Explain resource rejections and corrective options.
- **R16-FR-002** — Efficient logical result. Maintain one authoritative logical result with original and working references, record outcomes, compact cell outcomes, column statistics, quality issues, deduplication audit, and metrics. Allow on-demand detail materialization without requiring an eagerly expanded object per cell.
- **R16-FR-003** — Lazy processing. Provide basic dataset information automatically. Generate detailed profiling, detailed investigation materialization, and reports on demand. Avoid recalculation of completed stages when unnecessary.
- **R16-FR-004** — Full-result navigation. Apply applicable filtering, search and sorting to the complete relevant result before slicing pages. Prefer resource-aware backend slicing to rendering whole large tables in the browser.
- **R16-FR-005** — Execution progress. Show actual current and completed processing stages, elapsed time, and status, as applicable. Prevent duplicate requests for the same session. Use progress percentages and completion estimates only with a reliable basis.
- **R16-FR-006** — Session concurrency. Isolate reconciliation execution and data between sessions. Enforce one active reconciliation per session and configurable application-wide concurrency limits. Reject or defer new execution when capacity is unsafe and explain the busy state.
- **R16-FR-007** — Cleanup and session clearing. Support explicit session clearing and release applicable unused resources when inputs are replaced, the workflow is reset, temporary report generation completes, processing fails, or sessions expire or are abandoned. Coordinate with R17. Keep every resource needed by an accessible retained result. Resource pressure may evict the latest successful session result with clear user notification. Remove access to the complete result before releasing its required evidence. Confirmed explicit clearing and session expiry remove the result, subject to active-operation protection. Disable explicit clearing while reconciliation or export generation is active. Enforce the restriction at the application service or session management boundary. Preserve operation resources and re-enable clearing when active operations complete, fail or safely terminate. Timeouts, expiry and abandonment retain their existing cleanup policies.
- **R16-FR-008** — Timeout and safe cancellation. Apply appropriate execution time limits and report timeouts as `FAILED` with an actionable reason. Support `CANCELLED` only after safe cancellation is implemented. Preserve safe cleanup and consistent session state.
- **R16-FR-009** — Efficient report generation. Use existing results and selective scopes. Apply format-specific resource checks, including Excel worksheet and practical HTML browser limits. Use incremental generation where appropriate and meaningful progress where feasible. Explicitly fail when safe generation is impossible.
- **R16-FR-010** — Reproducible benchmarks. Define synthetic workloads covering identical and shuffled data, high mismatch rates, wide and duplicate-heavy inputs, composite keys, string normalization, numeric tolerances, keyless multiset comparison, Excel ingestion, and concurrent sessions.
- **R16-FR-011** — Benchmark measurements. Record dataset dimensions and characteristics, effective configuration, environment, hardware and available memory, total and stage times, peak memory, throughput, and result size as applicable. Measure parsing, detailed profiling and reporting separately from reconciliation.

### Non-functional requirements

- **R16-NFR-001** — Processing approach. Use in-memory processing in the initial release and keep the engine independent of presentation. Prefer efficient column-oriented and vectorized filtering, normalization, grouping, sorting, duplicate detection, matching, comparison and aggregation. Avoid unnecessary per-record Python processing and nested comparisons.
- **R16-NFR-002** — Workload scope. Target Small and Medium datasets. Support for Large workloads depends on dataset width, configuration complexity, available resources and validated deployment limits. Very large and Massive workloads carry no capacity guarantee.

## Configuration and defaults

### Dataset size categories

| Category | Records per dataset |
| --- | --- |
| Small | Up to 10,000 |
| Medium | Above 10,000 and up to 100,000 |
| Large | Above 100,000 and up to 1 million |
| Very large | Above 1 million and up to 10 million |
| Massive | Above 10 million |

### Proposed benchmark targets

These targets assume unique reconciliation keys, moderate width, basic rules and suitable resources. Benchmark hardware, runtime, memory and workload require validation. The million-record benchmark is exploratory and carries no public upload commitment.

| Records per dataset | Comparison columns | Proposed reconciliation time |
| ---: | ---: | --- |
| 1,000 | 20 | Under 1 second |
| 10,000 | 20 | Under 3 seconds |
| 100,000 | 20 | Under 15 seconds |
| 500,000 | 20 | Under 60 seconds |
| 1,000,000 | 20 | Under 120 seconds |

### Resource and display settings

| Setting | Value | Status |
| --- | --- | --- |
| Individual file size | 50 MB | Proposed configurable limit |
| Combined source and target file size | 100 MB | Proposed configurable limit |
| Records per dataset | 500,000 | Proposed configurable limit |
| Columns per dataset | 200 | Proposed configurable limit |
| Cells per dataset | 10 million | Proposed configurable limit |
| Concurrent reconciliation executions per session | 1 | Approved active-run rule. Listed among initial deployment proposals for validation. |
| Reconciliation execution time | 120 seconds | Proposed target. Hard timeout feasibility is open. |
| Dataset preview size | 100 records | Approved default under [R03](R03-data-preview-and-profiling.md) |
| Detailed page sizes | 25, 50, 100, 250, and 500 records | Proposed. Default 100 and maximum 500, pending usability and performance validation. |

Deployment capacities and proposed display settings require benchmark and deployment validation.

## Business rules

- **R16-BR-001** — Correctness across data boundaries. Preserve correctness and determinism regardless of internal optimizations. Key-based processing must not miss matches or duplicate groups across processing boundaries. Preview and investigation responsiveness do not reduce the reconciliation population.
- **R16-BR-002** — Combined limits and completeness. Apply all configured resource limits collectively. Limits can be customized for public hosted and local deployments. Reject unsafe combined workloads even below nominal input limits. Never silently truncate input, results, or reports.
- **R16-BR-003** — Explicit reconciliation execution. Filters, search, sort, page changes, view switching, preview size, format selection, and repeated export do not rerun reconciliation. Execution-affecting configuration changes require an explicit new run. Reparse only the affected input on explicitly applied parsing changes. Invalidate affected validation and readiness when input is replaced. Reserve for peak live resources during admitted ingestion or re-ingestion and release failed or superseded candidates without sacrificing authorized originals.
- **R16-BR-004** — Acceptance state separation. Distinguish any acceptance reevaluation from the original immutable execution result. The reevaluation lifecycle is open.
- **R16-BR-005** — Active resource protection. Protect resources needed by active reconciliation or export. Do not share sensitive dataset caches across sessions.
- **R16-BR-006** — Failure integrity. Never present partial or cancelled processing as successful reconciliation. Do not automatically retry expensive failures without explicit user action.
- **R16-BR-007** — Evidence for claims. Base performance claims on measurements. Proposed targets and limits remain subject to verification and are not deployment guarantees.

## Validation and error handling

Enforce resource settings at every applicable stage. Combine active-session, application-wide, and operation-specific limits with workload estimates. Explain safe rejection or deferral without presenting incomplete output as a complete result.

## Examples and edge cases

- At the proposed limits, a dataset with 100,000 records and 200 columns contains 20 million cells. It satisfies the proposed record and column ceilings and exceeds the proposed 10 million-cell ceiling.
- Change a result filter and export the filtered report. Neither operation reruns reconciliation, and the filtered export can include records beyond the displayed page.

## Acceptance criteria

- **R16-AC-001** — Workload scope and classification. Check classification at each record-count boundary. Run representative Small and Medium fixtures within validated deployment limits. Confirm conditional treatment for Large workloads and distinguish the exploratory million-record benchmark from an upload allowance. (R16-NFR-002, R16-BR-007)
- **R16-AC-002** — Stage checks and combined limits. Set test limits for file size, combined size, dataset dimensions, memory or result size. Verify targeted rejections during upload, ingestion, preparation, execution, detailed result and export stages as applicable. Verify a file below the byte limit can still be rejected for exceeding cell or combined resource bounds and is not truncated. Check actual parser work, dimensions and peak live resource admission during re-ingestion with an older version still owned. (R16-FR-001, R16-BR-002)
- **R16-AC-003** — Working storage and deterministic matching. Run shuffled keyed data whose matches or duplicate groups span internal processing boundaries. Verify deterministic outcomes and complete original counts. Inspect processing and logical result access to verify in-memory processing is presentation-independent, required references and diagnostics survive, and expanded cell objects are not required up front. (R16-FR-002, R16-NFR-001, R16-BR-001)
- **R16-AC-004** — Lazy processing and explicit reruns. Verify basic profiling is automatic and detailed profiling, detail materialization and export are on demand. Change filters, search, sort, page, view, preview size, and export settings and generate additional reports. Verify none initiates a new reconciliation or reduces its logical population. Confirm ingestion changes reparse and replacement invalidates readiness. (R16-FR-003, R16-BR-001, R16-BR-003)
- **R16-AC-005** — Pagination and scope. Filter, search, and sort a large result with qualifying records beyond the current page. Verify the complete result is used before rendering only the requested page and record access remains complete within approved limits. Verify changing the approved preview size default of 100 only changes preview display. (R16-FR-004, R16-BR-001, R16-BR-002)
- **R16-AC-006** — Progress and concurrency. Start a reconciliation and verify actual stage, elapsed time and status. Attempt another run from the same session. Reach the configured application-wide capacity with separate sessions and verify further work is rejected or deferred with a busy explanation and no shared dataset visibility. Confirm there are no unsupported percentages or completion estimates. (R16-FR-005, R16-FR-006, R16-BR-005)
- **R16-AC-007** — Cleanup and protection. Exercise input replacement, reset, report completion, failure, expiry, abandonment, and explicit session clearing. Verify eligible unused resources are released and no active execution or export loses required resources. Confirm session data is absent from shared sensitive caches. With sufficient resources, verify cleanup after replacement and a failed run preserves the latest successful result and its complete investigation and export evidence. Force retention pressure and verify eviction is communicated and leaves no misleading partial result. Verify permitted clearing and expiry remove the result, and active operations keep required references. During reconciliation and export generation in separate trials, invoke the clear command directly at the application boundary and verify rejection, intact ownership and consistent result or artifact publication. Verify clearing becomes available after completion, failure or supported safe termination. (R16-FR-007, R16-BR-005)
- **R16-AC-008** — Timeout, failure and cancellation. Trigger a configured timeout and verify `FAILED` with an actionable diagnostic and safe cleanup. Verify no partial result is treated as successful and no automatic expensive retry occurs. Where safe cancellation is implemented, verify cancellation correctly reports `CANCELLED` and preserves session consistency. (R16-FR-008, R16-BR-006)
- **R16-AC-009** — Export resource behavior. Generate a selectable report from an existing result and verify reconciliation has not rerun. Exercise Excel and HTML format limits and check actionable failure or complete supported output and meaningful progress where feasible. (R16-FR-009, R16-BR-002, R16-BR-003)
- **R16-AC-010** — Benchmark reproducibility. Review or reproduce synthetic scenarios covering the approved workload matrix. Verify machine and workload context, stage and total times, throughput, peak memory and result size are recorded where applicable. Verify separate parsing, profiling and export timings and that reported performance claims cite measured results. (R16-FR-010, R16-FR-011, R16-BR-007)
- **R16-AC-011** — Acceptance state separation. Compare an original execution and an acceptance reevaluation when the latter is available. Verify the reevaluation is identifiable as separate and the original outcome, configuration snapshot and acceptance result remain unchanged. (R16-BR-004)

Qualify the completed R18 experience under [Decision 68](open-decisions.md#decision-68--remaining-release-sequence). Measure export preview, projection, format generation and delivery as separate stages, with peak memory, temporary artifact volume and concurrent result retention. Configured upload byte ceilings and provisional export defaults do not establish benchmark-qualified processing capacity.

## Dependencies

[R01](R01-data-source-selection.md) and [R02](R02-data-ingestion-and-parsing.md) for input and parsing, [R03](R03-data-preview-and-profiling.md) for preview and profiling, [R04](R04-comparison-modes.md) and [R11](R11-reconciliation-engine.md) for matching and result invariants, [R12](R12-results-dashboard.md), [R13](R13-detailed-mismatch-analysis.md), and [R14](R14-report-generation-and-export.md) for navigation and reporting, [R17](R17-security-and-data-privacy.md) for session controls, and [R18](R18-ui-ux-design.md) for progress and rerun behaviour.

## Future enhancements

Disk-assisted and out-of-core processing, partition-aware matching, distributed reconciliation, persistent execution queues, background workers, database pushdown processing, and large-scale database reconciliation.

## Open technical decisions

- Validate workload thresholds, benchmark hardware and runtime, memory estimates and admission policy, deployment-specific upload and concurrency limits, and suitable throttling or reject-versus-defer behaviour.
- Decide physical result representation, compact outcome encoding, and memory trade-offs under the complete logical result contract.
- Validate pagination options and maximum preview size. Define acceptance reevaluation lifecycle without mutating historical execution results.
- Determine time-limit mechanism, hard timeout and worker isolation feasibility, safe cancellation, and format-specific report capacity.
