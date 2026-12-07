# R13 — Detailed Mismatch Analysis

## Approval status

Approved. Implementation is Not Started. Verification is Not Tested.

## Objective

Help users investigate reconciliation outcomes, explain differences, and trace results to original ingested records.

## Scope

Read-only record, column, data quality, and occurrence-level investigation of the authoritative R11 result.

## Functional requirements

- **R13-FR-001** — Investigation categories. Support applicable categories for all records, exact matches, matches with rules, mismatched records, source-only, target-only, invalid keys, duplicate exclusions, unresolved duplicate groups, conversion errors, and deduplicated records.
- **R13-FR-002** — Record-centric comparison. In applicable paired modes, show source and target values side by side for all ordinary comparison columns. Display cell outcomes, highlight differences, show mismatched column count, allow a mismatched-only column view, and provide access to original record details. Offer original values, normalized values, or both and explain the applied rules. For retained conversion-error pairs, show the pair and original values with error cells distinguished from nulls and preserve other applicable outcomes. Show the single primary cell outcome under R10 and the explanation for genuine versus normalization-induced null matches.
- **R13-FR-003** — Column-centric comparison. Let users select a comparison column in applicable paired modes and see affected records, original and applicable normalized values, relevant calculated differences, column statistics, applied rules, and outcomes. Display zero-denominator reconciliation or column rates as `N/A` and use authoritative outcome and rate definitions without recategorizing conversion errors as ordinary mismatches. Numeric comparison differences use unrounded normalized values. Preserve original values and rounded values where relevant to the explanation.
- **R13-FR-004** — Side-only records. Show the complete original record, including excluded and unmapped columns. Show the applicable key or positional reference and explain the unmatched outcome. Do not fabricate an opposite-side record.
- **R13-FR-005** — Invalid key details. Show side, original record reference, original key component values, applicable normalized key values, and invalid-key reason.
- **R13-FR-006** — Duplicate group details. For excluded and unresolved groups, show the affected reconciliation key, contributing source and target records, group counts, configured policy, and explanation. Do not present arbitrary pairings as confirmed matches.
- **R13-FR-007** — Conversion error details. Show side, original record reference, affected column, original value, expected type, failure reason, and applicable normalization configuration. Distinguish retained conversion-error pairs from original records excluded because a valid reconciliation key or keyless signature cannot be constructed. Show original references and diagnostics for excluded records without fabricating another side. Show ordinary conversion failures preserved as secondary diagnostics on invalid-key, side-only, or duplicate-disposition originals. Keep diagnostic occurrence counts distinct from distinct affected-record counts and never report those diagnostics as additional primary records. For EXCEL_CELL_ERROR show the original code and original dataset, worksheet and cell reference with the reason distinct from ordinary conversion failures. Preserve original logical and physical positions for delimited records.
- **R13-FR-008** — Deduplication audit view. Show dataset side, duplicate group or deduplication key, retained and removed records, original references, strategy, ordering columns and relevant values, and reasons for retention or removal. Show requested deduplication that remains unresolved, with its diagnostics and preserved originals, independently of any unresolved reconciliation duplicate group.
- **R13-FR-009** — Original record traceability. Provide the stable record ID, side, original filename, applicable worksheet, original row reference, ingested position, applicable reconciliation key, primary outcome, and relevant secondary issues. Keep the association between the execution ID and each original record available to detailed and filtered export under R14. Preserve both associations for a pair and the available side for an unmatched record. Preserve access to contributors in duplicate and occurrence groups, and retain comparison column identity for applicable cells.
- **R13-FR-010** — Filters, search, and sort. Support applicable filters for record and cell outcomes, mismatched column, side, mismatched column count, and numeric difference range. Combine filters. Support applicable search by reconciliation key or original record or row reference, and sort by key, mismatch count, or numeric difference magnitude.
- **R13-FR-011** — Pagination. Provide resource-aware pagination. Page size and displayed-row limits follow R16. Current page display does not truncate the logical result.
- **R13-FR-012** — Keyless occurrence groups. Show the selected normalized value combination, source and target occurrence counts, matched occurrences, source-only and target-only occurrence counts, and access to original contributing records. Support original row reference search. Use valid normalized null equality for occurrence groups. Conversion failures preventing a valid signature are available separately as conversion errors and cannot appear as null-matched occurrences. Show signature groups, exact and rule-based attribution counts, net surplus, and each original contributing record’s assigned primary outcome. Do not imply business identity or known opposite-side modification.

## Configuration and defaults

Default to Mismatched records in key-based and row-position modes, and Unmatched occurrences in keyless mode. Display original values by default.

## Business rules

- **R13-BR-001** — Numeric difference formulas. Show signed difference as `target - source`, absolute difference as `abs(target - source)`, and signed percentage difference as `(target - source) / abs(source) × 100` where applicable. For zero source and nonzero target, percentage difference is inapplicable. When both are zero it may be represented as zero. Do not substitute a denominator. Use the unrounded normalized source and target operands for numeric differences. For explanations preserve rounded values separately where applicable.
- **R13-BR-002** — Temporal and categorical differences. Show signed temporal differences in appropriate units after applicable normalization. For strings and Boolean values, show differing values and applicable rules. Distinguish null-to-null, null-to-non-null, and conversion errors.
- **R13-BR-003** — Original references. Use original record and row references. Generated display positions cannot substitute for those references.
- **R13-BR-004** — Complete-result navigation. Apply filters and search to the complete relevant result and reset pagination appropriately on filter changes. Filtering and sorting do not change authoritative reconciliation metrics.
- **R13-BR-005** — Mode restrictions. Key-based mode supports keys, pair details, invalid keys and duplicate reconciliation key investigation. Row-position supports pair details and original row searches, with key-specific investigation only if relevant to independent deduplication. Keyless shows occurrence details without fabricated conventional pairs or cell differences.
- **R13-BR-006** — Read-only deterministic explanations. Use deterministic explanations based on applied rules. Keep investigation read-only and outcomes immutable. Obtain different outcomes by changing configuration and executing a new reconciliation. AI-generated root cause analysis is outside the current capability.

## Validation and error handling

Show applicable categories, rules, and search options for the mode and outcome. Use R11 metrics and original references, and R16 limits for detailed display.

## Examples and edge cases

- With source `-100` and target `-90`, signed difference is `+10`, absolute difference is `10`, and signed percentage difference is `+10%`. A source of zero with a nonzero target has no percentage difference.
- A source-only row includes its original unmapped and excluded values and no invented target-side values.

## Acceptance criteria

- **R13-AC-001** — Categories and defaults. Open results in each mode and verify the default category and applicable category navigation, including quality and deduplication categories. (R13-FR-001, R13-BR-005)
- **R13-AC-002** — Paired record inspection. Open a paired record with multiple ordinary comparison columns. Verify side-by-side originals are the default, toggles show normalized or both values, each cell’s outcome and rule explanation is visible, differences are highlighted, and mismatched-only view narrows the columns without changing counts. Open original details. Check an error pair retains both original associations and other cell outcomes. Verify a cell satisfying rounding and tolerance shows one primary outcome and explanation, and original-null versus normalization-induced null matches are explainable. (R13-FR-002, R13-BR-006)
- **R13-AC-003** — Column view and calculations. Select a comparison column and verify affected records, original and normalized values, applied rule, outcomes, calculated differences, and authoritative statistics. Verify the negative-source example, zero source with nonzero target, and both-zero handling. Use normalized temporal values to verify signed differences, and inspect string, Boolean, null, and conversion cases for correct distinctions. Verify a zero-denominator column rate displays `N/A` and remains distinct from a defined 0%. Apply the separate signed percentage difference rule to value-level diagnostics. For normalized `100.004` and `100.013`, verify a difference of `0.009` when rounding is configured. Check both tolerance outcomes from R10 and confirm the rounded display does not replace the operands. (R13-FR-003, R13-BR-001, R13-BR-002)
- **R13-AC-004** — Side-only records. Inspect source-only and target-only examples. Verify full original records including excluded and unmapped columns, the applicable key or position, the outcome explanation, and no opposite-side fabrication. (R13-FR-004)
- **R13-AC-005** — Invalid key and duplicate details. Open an invalid composite key and verify side, original reference, original and normalized components and reason. Inspect excluded and unresolved duplicate groups and verify keys, contributing records from both sides, counts, policy and explanation without invented matches. (R13-FR-005, R13-FR-006)
- **R13-AC-006** — Conversion and deduplication audits. Inspect a conversion failure and verify all listed source diagnostics including normalization configuration. Inspect a removed record and verify side, group, retained and removed originals, strategy, order values where relevant, and reasons. Inspect one retained conversion-error pair and one excluded record with a failed matching key or signature. Verify the UI distinguishes these outcomes and does not invent an opposite-side record for the exclusion. Verify the R11 staged fixtures keep secondary diagnostics linked to the invalid-key, side-only, or duplicate-disposition original, and allow unresolved deduplication diagnostics alongside ordinary matches. Check worksheet/cell location and error code for Excel failures, including secondary diagnostics, and reliable original logical record and physical line spans for multiline delimited evidence. (R13-FR-007, R13-FR-008)
- **R13-AC-007** — Original traceability. Trace a record after preprocessing, sorting, and pagination. Verify stable ID and original reference remain the same. Check all applicable filename, worksheet, ingested position, key, primary outcome and secondary details. Verify the result can be exported with the required execution, dataset and original-row associations for both members of a pair, unmatched rows, group contributors and applicable cell column identities, including when filters are active. (R13-FR-009, R13-BR-003, R14-BR-003)
- **R13-AC-008** — Navigation over full result. With records on multiple pages, combine supported filters, search by key or original reference where applicable, and sort by key, count, and magnitude in appropriate modes. Verify matches outside the displayed page are returned, filter changes reset pagination, and authoritative metrics are unchanged. (R13-FR-010, R13-FR-011, R13-BR-004, R13-BR-005)
- **R13-AC-009** — Mode-specific inspection. Verify key-based key searches and duplicate inspection, and row-position pair and row-reference views with no reconciliation-key features except relevant independent deduplication. In keyless mode verify all occurrence counts and contributor links, search for an original row, and verify ordinary paired and cell mismatch details are unavailable. Verify valid normalized null occurrences group deterministically and a conversion error preventing a signature appears in conversion diagnostics outside those groups. Verify the exact-first keyless fixture shows one exact and two rule-based occurrences, net surplus and original assigned outcomes without suggesting matched business records. (R13-FR-012, R13-BR-005)
- **R13-AC-010** — Pagination limits and immutability. Navigate a large result within R16 page limits and verify earlier and later records remain accessible logically. Verify no operation can change a stored outcome. Reopen a filtered result and verify explanations are deterministic. Change configuration and confirm a new execution is required for new outcomes. (R13-FR-011, R13-BR-004, R13-BR-006)

## Dependencies

[R02](R02-data-ingestion-and-parsing.md) for physical references and lineage, [R04](R04-comparison-modes.md) for modes, [R07](R07-key-selection-and-validation.md) and [R08](R08-duplicate-handling.md) for key and duplicate investigation, [R09](R09-data-normalization.md) and [R10](R10-comparison-rules-and-tolerances.md) for conversion and rules, [R11](R11-reconciliation-engine.md) for authoritative results, [R12](R12-results-dashboard.md) for entry points, [R14](R14-report-generation-and-export.md) for filtered export, and R16 for display limits.

## Future enhancements

Character-level difference visualization, fuzzy similarity analysis, AI-assisted root cause analysis, and data correction and remediation.

## Open technical decisions

Delimited multiline references use original logical record and physical start/end lines under decision 37. Verify their rendering and retrieval. R11 defines keyless attribution. Physical signature and original-order tie-breaking representation remain open. Page size and maximum displayed rows are governed by R16.
