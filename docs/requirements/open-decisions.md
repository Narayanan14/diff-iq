# Technical decision log

Open topics will be addressed through technical design validation and implementation. The resolved section records product owner approvals from the Batch 1, Batch 2, and Batch 3 reviews and the consolidated requirements audit.

- Excel native value versus formatted display value preservation
- Decimal precision, overflow handling, and physical numeric representation
- Decimal rounding convention. Half-even is proposed and awaits approval.
- Execution identifier format
- Physical result, eligibility and diagnostic representation, compact cell status encoding, memory trade-offs, and implementation of the approved cell evaluation order. [R16](R16-performance-and-scalability.md#open-technical-decisions)
- Excel formula cache detection
- Practical report generation limits, including detailed offline HTML size and feasibility of splitting oversized Excel results. [R14](R14-report-generation-and-export.md#open-technical-decisions)
- Session expiry, abandonment detection, cleanup scheduling and hosting-specific lifecycle. Validate the proposed configurable 30-minute inactivity timeout and feasible warning. Active reconciliation and exports remain protected. [R17](R17-security-and-data-privacy.md#open-technical-decisions)
- Execution time-limit mechanism, hard timeout and worker isolation feasibility, and safe cancellation. The proposed 120-second target requires validation. [R16](R16-performance-and-scalability.md#open-technical-decisions)
- Benchmark environment and workload validation, deployment-specific resource limits, throttling, and safe admission or deferral at application-wide capacity. The approved one-active-run-per-session rule applies independently. [R16](R16-performance-and-scalability.md#open-technical-decisions)
- Dependency compatibility and version selection

## Open R01–R03 decisions

### R02 — Ingestion and parsing

- Physical line references for delimited records containing embedded line breaks.
- Classification and recovery for parsing errors other than malformed records, where requirements leave them unspecified.

### R03 — Preview and profiling

- Maximum supported preview size and detailed pagination options, pending resource, UI and usability validation. The approved preview default remains 100 records. [R16](R16-performance-and-scalability.md#configuration-and-defaults)
- Null-counting semantics before normalization.
- Distinct percentage denominator and treatment of nulls in distinct counts.
- Exact duplicate record count definition.
- Profiling type inference algorithm.

## Open R04–R10 decisions

- [R05, R08, R09 and R11 — Preparation implementation](R11-reconciliation-engine.md#open-technical-decisions). Choose the physical placement of data-dependent checks and the preview preparation cache, invalidation and verified reuse mechanisms.
- [R06 and R08 — Exclusions and deduplication roles](R06-column-mapping.md#open-technical-decisions). Clarify how ordinary comparison exclusions interact with deduplication keys and ordering columns.
- [R07 — Key recommendations and metrics](R07-key-selection-and-validation.md#open-technical-decisions). Define the recommendation algorithm and practical composite-key search limits. Confirm populations, units, and processing stages for key statistics and their relationship to R08 group metrics.
- [R08 — Identical-first matching](R08-duplicate-handling.md#open-technical-decisions). Define precise null treatment and deterministic occurrence-level traceability. Coordinate exact duplicate detection with the existing R03 profiling decision.
- [R09 — Normalization semantics](R09-data-normalization.md#open-technical-decisions). Decide Unicode forms and normalization operation order, handling of timezone-naive and daylight-saving cases, and default Boolean tokens and case sensitivity.
- [R10 and R11 — Keyless implementation](R11-reconciliation-engine.md#open-technical-decisions). Define physical null representation, efficient signature implementation and stable original-order tie breaking. The configurable null equality interaction with initial identical-first matching remains open under R08.

## Open R11–R14 decisions

- [R11 — Execution status](R11-reconciliation-engine.md#open-technical-decisions). Define the warning-to-status mapping.
- [R12 — Threshold defaults](R12-results-dashboard.md#open-technical-decisions). Decide default threshold values. Handling of unconfigured, mode-inapplicable and undefined criteria is tracked in M-01.
- [R14 — Physical export schemas](R14-report-generation-and-export.md#open-technical-decisions). Define field names, wide and long schemas, JSON schema and versioning, and format-specific representations of undefined metrics. Physical references for multiline delimited records remain open under R02.

## Open R15–R18 decisions

- [R15 — Configuration portability contract](R15-configuration-persistence.md#open-technical-decisions). Define the JSON schema, version and migration conventions, supported versions, and template metadata. Compatibility edge cases are tracked in M-03.
- [R15 and R17 — Untrusted input limits](R17-security-and-data-privacy.md#open-technical-decisions). Determine configuration size and structural limits and workbook archive expansion limits under validated deployment constraints.
- [R16 — Acceptance reevaluation](R16-performance-and-scalability.md#open-technical-decisions). Define the lifecycle of reevaluation while preserving the original immutable result and verdict.
- [R18 — Visual identity and supported layouts](R18-ui-ux-design.md#open-technical-decisions). Validate the proposed palette and logo direction, typography, spacing, component styling, dark appearance, and responsive and keyboard behavior within Streamlit.
- [R18 — Review presentation](R18-ui-ux-design.md#open-technical-decisions). Design how pending checks are presented within the approved two-stage workflow. Prior-result retention follows approved decision 21.

## Resolved decisions

| Decision | Previous status | Approved outcome |
| --- | --- | --- |
| 1. Single worksheet selection | Automatic selection was a proposed UI convenience pending confirmation. | Automatically select a workbook’s sole worksheet. Require explicit selection for multiple worksheets. Apply the rules independently to source and target. [R01](R01-data-source-selection.md#functional-requirements) |
| 2. Default preview size | A 100-record default was proposed. The exact default and maximum were open. | The preview defaults to 100 records, remains configurable, and shows all available records when the dataset has fewer than 100 records. Profiling statistics and reconciliation scope use the full dataset. The maximum is still open. [R03](R03-data-preview-and-profiling.md#configuration-and-defaults) |
| 3. Generated column names | The exact generated naming convention was open. | Use `column_1`, `column_2`, and so on by original one-based position for headerless datasets and populated columns missing headers. Preserve valid names and surface unresolved naming conflicts for schema and column mapping validation. [R02](R02-data-ingestion-and-parsing.md#functional-requirements) |
| 4. Malformed record handling | Parsing error classification and recovery were open where a specific policy had yet to be approved. | Malformed records block ingestion and reconciliation until corrected and successfully reingested. Report actionable diagnostics and allow retry. Explicitly approved exclusion and recovery with an ingestion audit are deferred. [R02](R02-data-ingestion-and-parsing.md#validation-and-error-handling) |
| 5. Explicit exclusions under Strict | The effect of intentional exclusions on Strict validation was open. | Explicit exclusions resolve selected structural differences for mapped and unmatched columns. Report exclusions separately. Other unresolved structural differences still block execution, and a valid ordinary comparison mapping is required. [R05](R05-schema-comparison.md#business-rules) |
| 6. Inferred types under Strict | The effect of inferred type differences under Strict was open. | Retain inferred differences in reports. Explicit compatible types and successful conversion can resolve applicable incompatibilities. Failed conversions follow the configured policy and do not satisfy Strict. Decision 17 defines the validation gates. Physical preparation implementation remains open. [R05](R05-schema-comparison.md#business-rules) |
| 7. Excluded comparison columns as reconciliation keys | Whether ordinary comparison exclusions affect reconciliation or deduplication roles was open. | A valid mapped pair retains its selected reconciliation key role and applicable key policies when excluded from ordinary comparison and cell statistics. Deduplication key and ordering interactions remain open. [R06](R06-column-mapping.md#business-rules) |
| 8. Default conversion failure policy | Both policies were supported and no default had been approved. | Strict blocking is the default, with actionable diagnostics and revalidation before retry. Report and continue is available by explicit selection. Apply mode-specific processing under decisions 10–11 and stage-based primary outcomes under decision 18. Physical eligibility and diagnostic representation remain open. [R09](R09-data-normalization.md#configuration-and-defaults) |
| 9. Identical-first duplicate matching | The role of normalization and comparison rules in identifying initially identical records was open. | Match initial occurrences using exact equality of applicable normalized comparison values within each key group. Apply rounding and tolerances only after unambiguous pairing. Null semantics and deterministic occurrence-level traceability remain open. [R08](R08-duplicate-handling.md#business-rules) |
| 10. Ordinary comparison conversion errors | Report and continue treatment and reconciliation denominators were open for paired conversions. | Preserve established pairs with ordinary comparison errors. Classify the failed cells and pair as conversion errors. Include pairs in compared and eligible counts and applicable denominators. Keep them separate from matches, ordinary mismatches and exclusions. [R11](R11-reconciliation-engine.md#business-rules) |
| 11. Conversion handling by mode and column role | Key, positional alignment, signature, and deduplication interactions with Report and continue were open. | Preserve positional alignment, exclude unusable matching keys and signatures with original accountability, and preserve records when deduplication keys or ordering conversions fail. Decisions 17–18 define the remaining validation gates and stage-based dispositions. Physical eligibility and diagnostic representation remain open. [R11](R11-reconciliation-engine.md#business-rules) |
| 12. Cell outcome precedence | The primary outcome was open when multiple rules explained equality. | Prioritize conversion errors and null handling. For valid non-null values, use exact, normalized, rounded, then tolerance match, with one primary cell outcome. Keep existing record precedence and initial identical-first restrictions. [R10](R10-comparison-rules-and-tolerances.md#business-rules) |
| 13. Null equality and record classification | The record outcome for null matches and the required keyless null policy were open. | Genuine original null matches can remain exact at record level. Normalization-induced null matches contribute to a rule-based record match. Keyless requires null equality. Reconciliation null keys never match. [R11](R11-reconciliation-engine.md#business-rules) |
| 14. Strict acceptance criteria | Rule-based matches, deduplication, explicit exclusions and related Strict edge cases were open. | Require a defined 100% overall match rate and zero applicable discrepancies, exclusions, conversion errors and unresolved quality issues. Approved rule-based matches, explicit exclusions and intentional deduplication can pass when other criteria hold. [R12](R12-results-dashboard.md#business-rules) |
| 15. Zero-denominator metrics | Zero-denominator handling was open. | Mark zero-denominator rates undefined and display `N/A`. Preserve the distinction from defined zero in structured exports. Empty comparisons fail Strict acceptance. [R11](R11-reconciliation-engine.md#metric-formulas) |
| 16. Mandatory detailed export traceability | Mandatory versus optional original file and row reference fields were open. | Retain execution and original record identifiers, dataset associations and applicable original row, file, worksheet, key, outcome, contributor and cell identity information. Custom and filtered detail preserve the same guarantees. [R14](R14-report-generation-and-export.md#business-rules) |
| 17. H-01 — Two-stage validation | The audit found that pre-execution gates and data-dependent preparation were insufficiently distinguished. | Known preliminary blockers prevent execution. Pending data-dependent checks allow preparation once preliminary checks pass. A blocking preparation failure is `VALIDATION_FAILED` before matching and publication. Deduplication preview prepares separately, and compatibility cannot pass until applicable checks complete. [R11](R11-reconciliation-engine.md#preliminary-and-data-dependent-gates) |
| 18. H-02 — Stage-based primary classification and eligibility | The audit found under-specified eligibility and outcome attribution for overlaps, unmatched records and unresolved duplicates. | The final disposition establishes exactly one primary outcome per original for completed runs. Unmatched originals and retained error pairs stay eligible. Invalid keys, unusable matching signatures, excluded or unresolved duplicates, and deduplicated records are outside eligibility. Preserve secondary diagnostics. Unresolved requested deduplication blocks Strict acceptance independently of matching. [R11](R11-reconciliation-engine.md#eligibility-and-original-accountability) |
| 19. H-03 — Exact-first keyless occurrence attribution | The audit found that group totals did not define exact or rule-based contributor outcomes, or side coverage. | Attribute identical originals first, then same-signature rule-based occurrences, then net surplus. Use stable original-record order for ties without affecting aggregate counts or implying business identity. Publish applicable occurrence metrics and original contributor outcomes. [R11](R11-reconciliation-engine.md#exact-first-keyless-occurrence-attribution) |
| 20. H-04 — Independent rounding and tolerance | The audit found ambiguity about whether unsuccessful rounded equality changes tolerance operands. | Test rounded normalized equality first. Use unrounded normalized operands for numeric tolerances and differences, including the relative source denominator and ANY/ALL. Preserve rounded values for explanation where relevant. [R10](R10-comparison-rules-and-tolerances.md#independent-rounding-and-absolute-tolerance) |
| 21. M-04 — Latest-result retention (Option B) | Immutable result provenance was assigned in Architecture Batch 2. Prior-result access after changes remained open. | Retain only the latest successfully completed result within the active session, subject to resources. Replacement, reparse or execution-affecting configuration changes make it stale. Filters, sorting, pagination and export preferences leave freshness unchanged. A new successful run replaces it. Failure preserves it if resources permit. Notify on capacity eviction. Permitted clearing and expiry remove it. Investigation and exports use its immutable snapshot, original input versions and provenance. An accessible result must remain complete. M-06 still governs active-operation clearing. [R11](R11-reconciliation-engine.md#business-rules) · [R16](R16-performance-and-scalability.md#functional-requirements) · [R18](R18-ui-ux-design.md#business-rules) |
| 22. M-06 — Active-operation clearing (Option A) | Explicit clearing during reconciliation or export generation needed a policy. | Disable explicit clearing during either active operation, explain why in the UI, and reject the command at the application boundary. Restore confirmed clearing after active work completes, fails or safely terminates. Preserve active ownership, timeout and abandoned-session cleanup. Cooperative cancellation remains optional and requires validation. [R16](R16-performance-and-scalability.md#functional-requirements) · [R17](R17-security-and-data-privacy.md#business-rules) · [R18](R18-ui-ux-design.md#functional-requirements) |
| 23. L-02 — Explicit metric status (Option B) | In-scope mode-inapplicable metrics needed an explicit export policy. | Machine-readable reports represent each in-scope metric as DEFINED with its numeric value, UNDEFINED with no numeric value, or NOT_APPLICABLE with no numeric value. Keep defined zero distinct and retain in-scope inapplicable metrics. Scope and mode restrictions still govern detailed content. Physical encoding remains subject to design and validation. [R14](R14-report-generation-and-export.md#business-rules) |
| 24. Supported delimited file extensions | The initial delimited extension list was open. | Accept .csv, .tsv, .txt, .psv, .dat and .tab case-insensitively. Validate actual content, reject unsupported or unsafe uploads with corrective guidance, and keep the effective delimiter independent of extension. Automatic detection remains the default draft and manual/custom overrides are supported. Detection, decoding and record parsing belong to R02. [R01](R01-data-source-selection.md#functional-requirements) |
| 25. Excel worksheet visibility | The eligible worksheet set and visibility labels were open. | Include visible, hidden and very hidden worksheets in original workbook order with original names and identities. Label hidden and very hidden choices. Exclude chart sheets and other non-worksheets. Automatically select the sole eligible worksheet, require an explicit choice for multiple, and report when none is selectable. Preserve workbook contents and visibility. Visibility does not control access. [R01](R01-data-source-selection.md#functional-requirements) |

## Open audit findings

| Finding | Affected requirements | Open issue | Resolution stage |
| --- | --- | --- | --- |
| M-01 | R11–R14 | Define column conversion-error denominators and configurable acceptance handling for undefined, omitted, or inapplicable criteria. | Before metrics and configurable acceptance implementation |
| M-02 | R02, R09, R11, R17 | Define zero-record and header-only ingestion, and downstream treatment of missing Excel formula caches. Reliable cache detection remains a technical decision. | Before ingestion implementation |
| M-03 | R01, R04, R15, R18 | Define missing expected worksheet behavior, changed input format, and inactive mode-specific settings in reusable configuration. | Before configuration implementation |
| M-05 | R10, R12, R17, R18 | Locate discoverable controls for acceptance thresholds, ANY/ALL tolerance, and raw CSV opt-in. | UI design |
| M-07 | R03, R05, R11, R12 | Define the acceptance evaluation handoff and ownership of inferred type information when detailed profiling is optional. | Architecture |

H-01 through H-04 are resolved as product decisions 17–20. L-01 is corrected in R09-BR-005 and decision 8. Decisions 21–23 resolve M-04, M-06 and L-02. Physical retention, clearing enforcement and export encoding remain subject to implementation validation. M-05 is addressed in UI design and M-07 in logical architecture. M-01 through M-03 retain their designated resolution stages. R01 selection evidence is recorded in the [traceability matrix](traceability-matrix.md#r01-selection-evidence).

## Product owner review

- Review unresolved compatibility, validation, deployment and usability details across the documented requirements.
- Clarify the boundaries between comparison modes, including how validation and conversion errors affect each mode and its acceptance evaluation.
- Performance and report limits require validation. Confirm measurable targets and the conditions under which they will be evaluated.
