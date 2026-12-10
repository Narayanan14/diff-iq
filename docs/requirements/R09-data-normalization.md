# R09 — Data Normalization

## Approval status

Approved. Implementation is In Progress. The settings, typed preparation and normalized preview increment has [scoped acceptance evidence](traceability-matrix.md#r09-normalization-evidence). R10/R11 comparison and execution remain pending.

## Objective

Standardize values for comparison while preserving original ingested records.

## Scope

Configurable string, numeric, temporal, null, and Boolean normalization and conversion failure handling. R10 defines comparison equality, rounding, and tolerances.

## Functional requirements

- **R09-FR-001** — Normalization settings. Support global normalization defaults and column-specific overrides. Validate settings against configured types and reject incompatible combinations.
- **R09-FR-002** — String operations. Support configurable case normalization for case-insensitive comparison, leading and trailing whitespace trimming, collapsing consecutive whitespace, removing all whitespace, and Unicode normalization.
- **R09-FR-003** — Numeric conversions. Support explicit integer and decimal conversion with configurable thousands separators, decimal separators, and scientific notation. Preserve numeric meaning and avoid uncontrolled precision loss.
- **R09-FR-004** — Temporal conversions. Support automatic date or timestamp format detection, explicit format configuration, independent source and target date formats, timezone conversion, and preparation for date-only comparison.
- **R09-FR-005** — Null representations. Allow users to specify null representations, including actual nulls, empty strings, whitespace-only strings, and literals such as `NULL`, `None`, `NaN`, `N/A`, `NA`, and `-`. Preserve distinctions between original representations where the format permits. Preserve whether a compared null was genuinely null at ingestion or resulted from explicit normalization, so R10 and R11 can explain and classify the outcome.
- **R09-FR-006** — Boolean conversion. Support explicitly configured Boolean conversion using equivalent representations. Example token pairs include `true` and `false`, `yes` and `no`, and `1` and `0`.
- **R09-FR-007** — Conversion failure policy and retry. Support Strict blocking and explicitly configurable Report and continue. After a Strict conversion failure, allow correction of the input, changes to normalization settings, or explicit selection of Report and continue. Revalidate the configuration and affected data before executing again.
- **R09-FR-008** — Normalization traceability. Provide access to original and normalized values for investigation and reporting and explain the rules applied.
- **R09-FR-009** — Key revalidation. Revalidate affected reconciliation and deduplication keys after normalization and make normalization-induced key collisions visible.

### Non-functional requirements

- **R09-NFR-001** — Determinism. Identical input and configuration produce identical normalized results.

## Configuration and defaults

Potentially destructive normalization rules are disabled by default. Column-level settings override applicable global defaults. Strict blocking is the default conversion failure policy. Report and continue is an explicitly configurable alternative. [Decisions 54–58](open-decisions.md#r09-product-decision-resolution) define the effective settings cascade, fixed transformation order and exact conversion domains.

## Business rules

- **R09-BR-001** — Working values only. Apply normalization to working representations. Preserve original ingested values unchanged.
- **R09-BR-002** — Explicit normalization. Inferred types are informational and never trigger automatic conversion. Use explicit compatible type configuration under R05 and R06 when conversion is needed to resolve a Strict schema incompatibility, and count it as resolved only if the required conversion succeeds. Do not silently apply string normalization to every column. Apply Boolean interpretation only to explicitly configured columns and null-like literal conversion only as configured. For R08 identical-first matching, use applicable normalized comparison values before applying comparison rounding or tolerances. Preserve typed Excel errors and their original references. Explicit normalization or type conversion cannot resolve them into valid data, nulls or ordinary strings. Use the applicable role-specific validation and data quality policy in decision 38.
- **R09-BR-003** — Ambiguous date input. Require an explicit format whenever a date or timestamp representation is ambiguous.
- **R09-BR-004** — Strict conversion failures. Strict blocking prevents reconciliation from completing successfully when configured type conversions fail. Decision 62 also blocks preserved typed Excel errors in active ordinary comparison columns even without configured conversion. Identify the affected dataset, record, column, original value, applicable expected type, and failure reason. Preserve original ingested values and keep failed conversions distinct from ordinary nulls.
- **R09-BR-005** — Reported conversion failures. Under Report and continue, identify affected records and columns and preserve expected types, original values and reasons. Keep conversion failures distinct from nulls. Apply the approved mode- and stage-specific rules in R11. Keep established ordinary-error pairs and preserve positional alignment. An ordinary error on an invalid-key record, conclusively unmatched original, or unresolved or excluded duplicate is a secondary diagnostic when the stage establishes another primary disposition. Failed matching keys and failed signature construction have the approved conversion exclusion outcomes. Deduplication failures preserve records as required by R08. A failed required conversion under Strict schema validation still blocks before matching.

## Validation and error handling

Validate configured operations against their type under R09-FR-001. Ambiguous dates require explicit formatting under R09-BR-003. Apply R07 and R08 key validation after normalization. Decisions 54–58 govern role coverage, provenance, token compatibility, rejection and exactness. Verify the configured operation order, exact domain boundaries, mixed unambiguous temporal formats, localization failures and Boolean token conflicts in AC-001–009.

## Examples and edge cases

- With an explicit day-first format, `01/02/2026` means 1 February. With month-first it means 2 January. Ambiguous input requires the configured format.
- A column configured to interpret `N/A` as null can still expose the original `N/A` value in record details.

## Acceptance criteria

- **R09-AC-001** — String operations and opt-in. Verify that unconfigured destructive string operations leave representative values intact. Enable case normalization, trimming, whitespace collapse, whitespace removal, and Unicode normalization in separate trials. Verify each working result under its configured semantics, including an equivalent Unicode sequence under the selected form, and confirm original values and unconfigured columns are preserved. (R09-FR-002, R09-BR-001, R09-BR-002)
- **R09-AC-002** — Overrides, validation, and determinism. Configure a global rule and a different compatible column override. Verify the override applies to that column and other eligible columns use the global rule. Reject an incompatible operation for the type. Repeat the run with identical inputs and settings and verify identical normalized values. (R09-FR-001, R09-NFR-001)
- **R09-AC-003** — Numeric formats. Convert fixtures to integer and decimal using configured thousands and decimal separators and scientific notation where configured. Check the exact expected numeric values within the supported representation. Verify an inferred numeric type alone does not convert a value such as `00123`. (R09-FR-003, R09-BR-002)
- **R09-AC-004** — Temporal formats and ambiguity. Use unambiguous inputs for automatic format detection and independent explicit source and target formats for an ambiguous date. Verify the ambiguous date requires explicit configuration. Verify a configured timezone conversion preserves the represented instant and date-only preparation exposes the expected date under the configured timezone. (R09-FR-004, R09-BR-003)
- **R09-AC-005** — Null representation control. Configure selected null-like representations and leave others unconfigured. Verify configured values normalize as defined, unconfigured literal text remains literal, and originally distinguishable representations remain accessible. Compare two actual nulls and then an empty string versus literal `N/A` with both explicitly normalized to null. Verify both cells are null matches with null equality enabled, with original representations and normalization provenance available for record-level classification. (R09-FR-005, R09-BR-001, R09-BR-002)
- **R09-AC-006** — Explicit Boolean conversion. Configure accepted true and false tokens on one column. Verify the resulting Boolean values and that identical tokens on an unconfigured column stay unchanged. (R09-FR-006, R09-BR-002)
- **R09-AC-007** — Default Strict failures and retry. Without selecting a policy, submit an invalid value for a configured conversion. Verify Strict prevents successful completion, diagnostics identify the dataset, record, column, original value, expected type, and reason, and the original value is preserved without a null substitution. Retry in separate trials after correcting the input, changing normalization settings, and explicitly selecting Report and continue. Verify the configuration and affected data are revalidated before execution. (R09-FR-007, R09-BR-001, R09-BR-004)
- **R09-AC-008** — Report and continue. Under explicitly configured Report and continue, use valid and invalid values in the same dataset. Verify record and column flags, original values, expected type, reason, separate failure status from ordinary null, and accounting for originals. Verify remaining valid data proceeds under the approved R11 treatment. In the keyed and positional modes verify retained pairs preserve other applicable cell outcomes and later positional pairs remain aligned. Verify failed matching keys or signatures are never converted into valid null matches. Verify deduplication failures preserve original records and diagnostics before subsequent reconciliation policies. Verify the R11 overlapping-error fixture retains secondary diagnostics on the invalid-key and source-only records without changing their primary dispositions. Verify preserved Excel errors remain distinct from genuine nulls and matching text across applicable normalization paths and carry EXCEL_CELL_ERROR. (R09-FR-007, R09-FR-008, R09-BR-001, R09-BR-005, R11-BR-003)
- **R09-AC-009** — Traceability, key collisions, and comparison stages. Normalize distinct original values into the same reconciliation or deduplication key. Verify original and normalized values, rules, key revalidation, and visible collisions. In Strict schema validation, verify explicit successful type conversion resolves the relevant incompatibility, while a failed conversion follows the configured policy and does not resolve it. For identical-first matching, verify records with exactly equal normalized comparison values match initially and values made equal only through rounding or tolerances do not enter that initial match. (R09-FR-008, R09-FR-009, R09-BR-001, R09-BR-002, R08-BR-006)

## Dependencies

[R02](R02-data-ingestion-and-parsing.md) for value preservation, [R03](R03-data-preview-and-profiling.md) for inferred profiles, [R07](R07-key-selection-and-validation.md) and [R08](R08-duplicate-handling.md) for key revalidation, [R10](R10-comparison-rules-and-tolerances.md) for rounding, tolerance and equality, R11 for conversion classification, and R13 and R14 for investigation and reports.

## Future enhancements

Custom transformation expressions, derived columns, user-defined normalization functions, and AI-assisted normalization recommendations.

## Preparation and downstream execution

Use the approved two-stage validation and stage-based outcomes under [R11](R11-reconciliation-engine.md). A required failed Strict compatibility conversion blocks preparation even under Report and continue. R10 owns comparison outcomes and R11 owns final surviving-key eligibility and matching. Physical diagnostics and result publication follow those boundaries.
