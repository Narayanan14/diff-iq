# R12 — Results Dashboard

## Approval status

Approved. Implementation is Not Started. Verification is Not Tested.

## Objective

Provide a clear, comprehensive, mode-aware overview of a reconciliation execution and its outcomes.

## Scope

Present the authoritative execution results and acceptance evaluation, with drill-down into R13.

## Functional requirements

- **R12-FR-001** — Dashboard sections. Provide six primary sections: execution overview, reconciliation summary, record outcome distribution, schema comparison summary, column comparison statistics, and data quality and preprocessing summary. Make each section mode-aware.
- **R12-FR-002** — Execution overview. Show execution ID, source and target filenames, applicable worksheets and keys, comparison mode, start time, duration, execution status, compared and excluded columns, and access to the effective configuration snapshot.
- **R12-FR-003** — Reconciliation summary. Display overall match rate as the primary rate, paired match rate where applicable, eligible and original coverage on each side, exact and rule-based matches, applicable mismatched pairs, side-only outcomes, and original and eligible counts. Explain definitions and formulas through labels, tooltips, or supporting text. Distinguish overall from paired match rate. Show retained conversion-error pairs separately from ordinary mismatches and matching-key or signature exclusions. Use the R11 counts and rates without dropping retained error pairs from denominators. For keyless results, show exact and rule-based matched occurrences, total matched occurrences, net side-only surplus, and eligible and original side coverage under R11. Use occurrence groups without ordinary paired metrics or implied record identity.
- **R12-FR-004** — Record outcome visualizations. Use the approved donut chart concept for reconciliation outcomes. Present preprocessing and quality exclusions separately. Provide independent source and target accountability with stacked bars or an equivalent clear visualization and supporting counts.
- **R12-FR-005** — Schema comparison summary. Display both column counts, mapped and unmapped columns, source-only and target-only columns, inferred type and column order differences, ambiguous or duplicate names, explicit exclusions, and unresolved differences. Differentiate intentional exclusions from unresolved incompatibilities and provide detailed schema access.
- **R12-FR-006** — Column statistics. In applicable paired modes, show compared count per column, exact, normalized, rounded, tolerance and null matches, value and null mismatches, conversion errors, and mismatch counts and rates. Provide a ranked mismatch visualization and detailed table. Explain why cell mismatches can outnumber mismatched record pairs.
- **R12-FR-007** — Data quality and preprocessing summary. Show original and eligible counts, intentional deduplication, invalid keys, excluded duplicates, unresolved duplicates, and conversion errors and exclusions. Distinguish intentional removal from quality exclusions. Keep retained conversion-error pairs in eligible counts. Report matching-value conversion exclusions separately and include them in side-specific original-record accounting. Show primary dispositions and separate secondary diagnostics, distinguishing diagnostic occurrence counts from distinct affected-record counts. Distinguish unresolved requested deduplication from unresolved reconciliation duplicates.
- **R12-FR-008** — Acceptance configuration. Support Informational, Strict, and Configurable thresholds. Threshold criteria support minimum overall match rate, maximum mismatched pairs, maximum source-only and target-only counts, and Boolean permission for data quality exclusions. Display configured criteria, expected and actual values, and each criterion's outcome.
- **R12-FR-009** — Investigation navigation. Provide drill-down from applicable metrics, charts, and tables to R13.

## Configuration and defaults

Informational is the default acceptance mode. Under Configurable thresholds, permission to allow data quality exclusions defaults to No.

## Business rules

- **R12-BR-001** — Outcome chart counting. Count each paired comparison unit once and each unmatched record once. For keyless comparison, show occurrence units. Present excluded and preprocessing records separately from ordinary comparison units. Show a retained conversion-error pair as one comparison unit, separate from ordinary mismatches and from excluded records. Each original-side summary still counts its own contributing record.
- **R12-BR-002** — Column denominators and scope. Use the count of evaluated pairs for the relevant column as denominator. Exact treatment of conversion errors in evaluated-pair counts follows R11 once decided. Excluded ordinary comparison columns contribute no ordinary column statistics. Use one primary cell outcome under R10. Display zero-denominator column rates as `N/A` and distinguish them from defined 0% rates.
- **R12-BR-003** — Informational acceptance. Show results without evaluating pass or fail. Use `NOT_EVALUATED`.
- **R12-BR-004** — Strict acceptance. Produce `PASS` only when the overall match rate is defined and equals 100% and every applicable disqualifying count is zero: ordinary mismatched pairs, source-only records or occurrences, target-only records or occurrences, conversion errors affecting reconciliation, invalid-key exclusions, duplicate exclusions, unresolved reconciliation duplicate groups, and other unresolved data quality issues affecting reconciliation. Otherwise return `FAIL`. Use occurrence outcomes in keyless mode without inventing paired mismatches. Intentional deduplication performed as configured, explicit column exclusions, resolved inferred type differences, and accepted normalization, rounding, tolerance, or null matches do not independently prevent `PASS`. Strict acceptance is independent of execution status and Strict schema, conversion, invalid-key, and duplicate-key handling. An unresolved requested deduplication operation prevents Strict `PASS`, even when all eligible reconciliation records match. Keyless can pass with exact or rule-based occurrences, mathematically 100% overall agreement, no surplus, and all other applicable conditions satisfied.
- **R12-BR-005** — Threshold acceptance. All configured applicable criteria must be satisfied for `PASS`. Explicitly identify mode-inapplicable criteria. Support Boolean data quality exclusion permission only, without granular or percentage-based exclusion thresholds. Intentional deduplication alone is not a data quality exclusion. Treat undefined metrics explicitly. Never silently treat an undefined metric as meeting a configured threshold.
- **R12-BR-006** — Acceptance verdict and execution status. Support acceptance verdicts `PASS`, `FAIL`, and `NOT_EVALUATED`. Acceptance evaluation is independent of execution status and validation policies. Successful reconciliation can have a `FAIL` verdict.
- **R12-BR-007** — Mode applicability. In keyless mode show occurrence outcomes and independent configured deduplication statistics. Treat key metrics, ordinary paired mismatches, and ordinary cell and column mismatch statistics as inapplicable. Row-position mode shows applicable paired and column statistics without requiring key statistics. Clearly distinguish unavailable or inapplicable metrics from numeric zero.
- **R12-BR-008** — Authoritative metrics. Use the R11 metrics and stored acceptance evaluation. Dashboard filtering and drill-down do not change authoritative metrics. Display undefined reconciliation and coverage rates as `N/A` and distinguish them from numeric zero. When a dashboard presents `N/A`, explain whether the metric is undefined or inapplicable to the mode. A defined numeric zero remains numeric.

## Validation and error handling

Use the execution’s mode and applicable metric definitions. Clearly surface criteria that cannot apply under that mode. Preserve the distinction between engine validation messages and acceptance evaluation.

## Examples and edge cases

- The R11 example shows 9,500 paired comparison units and 540 unmatched records in the ordinary outcome distribution. The separate source and target summaries account for 10,000 and 9,800 originals.
- The same example contains 150 intentionally deduplicated records and 110 data quality exclusions, for 260 preprocessing removals and exclusions.
- A successful execution may fail a configured minimum overall match rate. Show execution status and acceptance verdict independently.
- In the R11 retained-error example, show two exact matches, one retained conversion-error pair, zero ordinary mismatches and zero exclusions, with paired and overall rates of 66.67%.
- When all eligible pairs match under the effective configuration, including accepted tolerance matches, and no unresolved quality issue remains, Strict can pass even with intentional deduplication. When all records are excluded and overall match rate is `N/A`, Strict fails.

## Acceptance criteria

- **R12-AC-001** — Six sections and overview. Open a completed execution and verify all six sections and applicable metadata, including exact execution status, selected and excluded columns, and access to the captured configuration. (R12-FR-001, R12-FR-002)
- **R12-AC-002** — Authoritative summary. Use the R11 worked example and compare dashboard counts and percentages to the result. Verify overall match rate is primary, paired match rate is separately labeled, and definitions and formulas are available. In the retained conversion-error example, verify 66.67% paired and overall rates and three eligible records per side. Contrast defined 0% with `N/A` when the denominator is zero. Verify the overlapping-error and exact-first keyless examples agree with R11, including eligible populations, separate exact and rule-based occurrences, and all side coverage rates. (R12-FR-003, R12-BR-008, R11-BR-007)
- **R12-AC-003** — Outcome chart and accountability. Verify the donut counts 9,500 pairs once and 540 unmatched records in the R11 example. Verify preprocessing and quality counts are separate. Compare source and target accountability charts and supporting counts independently against each original population. Verify the retained-error fixture shows two exact and one conversion-error chart units without additional mismatch or exclusion units, and one corresponding error record per side in the side-specific charts. (R12-FR-004, R12-BR-001)
- **R12-AC-004** — Schema detail. Use a result with unmapped columns, type and ordering differences, explicit exclusions, unresolved differences, and ambiguous or duplicate names where applicable. Verify summary fields, clear distinction between exclusions and unresolved differences, and access to details. (R12-FR-005)
- **R12-AC-005** — Column statistics and denominator. Use a paired result with multiple mismatched cells in a single record, excluded columns, and all applicable cell outcomes. Verify column-level counts and rates use the relevant evaluated-pair denominator under the approved metric rules. Verify the ranked view, detailed table, and explanation of cell versus record counts. Verify the overlapping rounding/tolerance example contributes only to the rounded count. Verify a zero-denominator column rate shows `N/A`. (R12-FR-006, R12-BR-002)
- **R12-AC-006** — Preprocessing totals. Use the worked example and verify 150 intentional removals, 110 quality exclusions, and 260 combined removals and exclusions. Verify per-side original and eligible counts and separate invalid-key, excluded-duplicate, unresolved-duplicate, and conversion counts when present. Verify only conversions that prevent matching key or signature construction appear as matching-value exclusions. Retained error pairs remain eligible and do not inflate exclusion counts. Verify ordinary conversion diagnostics on excluded, side-only, and unresolved duplicate records do not add primary outcomes. Show both diagnostic occurrences and distinct affected originals, with unresolved deduplication reported separately. (R12-FR-007, R12-BR-005)
- **R12-AC-007** — Informational and Strict acceptance. Verify default Informational produces `NOT_EVALUATED`. Under Strict, verify complete agreement without unresolved issues passes and an unambiguous disagreement or unresolved issue fails. Verify an otherwise successful execution remains successful when acceptance fails. Exercise each Strict failure condition independently, including zero comparison units and a conversion-error pair. Verify permitted intentional deduplication, explicit exclusions, resolved inferred types, and accepted normalization, rounding, tolerance and null matches do not independently block acceptance. Verify keyless Strict uses applicable occurrence-based criteria. For all three R11 zero-record scenarios, verify successful warning status with Strict `FAIL` and Informational `NOT_EVALUATED`. Verify both R11 unresolved fixtures fail Strict with no fabricated ordinary mismatches. Verify a fully agreeing keyless population can pass with accepted rule-based occurrences when all other conditions are satisfied. (R12-FR-008, R12-BR-003, R12-BR-004, R12-BR-006, R11-BR-008)
- **R12-AC-008** — Threshold criteria. Configure each supported threshold and vary its actual result to pass and fail. Verify PASS needs every configured applicable criterion. With a reported quality exclusion, verify default Boolean permission disallows it unless enabled. With intentional deduplication only, verify the data quality criterion does not fail for that reason. Verify displayed expected and actual values and per-criterion results. Use an undefined rate for a configured threshold. Verify the dashboard identifies it explicitly without silently treating it as satisfied. (R12-FR-008, R12-BR-005, R12-BR-006)
- **R12-AC-009** — Mode-aware sections and criteria. Compare keyless and row-position results. Verify keyless shows occurrence counts and applicable deduplication statistics, flags mismatched-pair thresholds explicitly as inapplicable, and omits ordinary mismatch statistics. Verify row-position shows applicable paired and column metrics without requiring keys. Compare true zero with unavailable metrics. Verify contextual labels or help distinguish an undefined rate from an inapplicable metric wherever shown. (R12-FR-001, R12-BR-005, R12-BR-007)
- **R12-AC-010** — Drill-down and filters. Drill down from a metric, chart, and table. Verify each opens the relevant R13 view and filtering does not recalculate authoritative metrics or alter acceptance evaluation. (R12-FR-009, R12-BR-008)

## Dependencies

[R05](R05-schema-comparison.md) for schema, [R06](R06-column-mapping.md) for mapping, [R08](R08-duplicate-handling.md) for deduplication, [R10](R10-comparison-rules-and-tolerances.md) for cell outcomes, [R11](R11-reconciliation-engine.md) for authoritative metrics and execution status, [R13](R13-detailed-mismatch-analysis.md) for drill-down, and R18 for interface guidance.

## Future enhancements

Historical reconciliation trends, cross-execution comparisons, scheduled reconciliation dashboards, and AI-generated insights.

## Open technical decisions

- Default configurable threshold values, handling of unconfigured and mode-inapplicable criteria, and exact evaluation of thresholds against undefined metrics.
- Conversion-error treatment in per-column evaluated-pair denominators, coordinated with R11.
