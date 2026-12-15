# Technical decision log

Open topics will be addressed through technical design validation and implementation. The resolved section records product owner approvals from the Batch 1, Batch 2, and Batch 3 reviews and the consolidated requirements audit.

- Verify native Excel fidelity and separate display evidence under decision 27.
- Decimal precision, overflow handling, and physical numeric representation
- Execution identifier format
- Physical result, eligibility and diagnostic representation, compact cell status encoding, memory trade-offs, and implementation of the approved cell evaluation order. [R16](R16-performance-and-scalability.md#open-technical-decisions)
- Excel formula cache detection
- Physical export budgets, including offline browser capacity and feasibility of Excel row partitioning under approved detail defaults. [R14](R14-report-generation-and-export.md#open-technical-decisions)
- Session expiry, abandonment detection, cleanup scheduling and hosting-specific lifecycle. Validate the proposed configurable 30-minute inactivity timeout and feasible warning. Active reconciliation and exports remain protected. [R17](R17-security-and-data-privacy.md#open-technical-decisions)
- Execution time-limit mechanism, hard timeout and worker isolation feasibility, and safe cancellation. The proposed 120-second target requires validation. [R16](R16-performance-and-scalability.md#open-technical-decisions)
- Benchmark environment and workload validation, deployment-specific resource limits, throttling, and safe admission or deferral at application-wide capacity. The approved one-active-run-per-session rule applies independently. [R16](R16-performance-and-scalability.md#open-technical-decisions)
- Dependency compatibility and version selection

## Open R01–R03 decisions

### R02 — Ingestion and parsing

- Verify original logical and physical line references across approved encodings and newline conventions under decision 37.
- Classification and recovery for parsing errors other than malformed records, where requirements leave them unspecified.

### R03 — Preview and profiling

- Maximum supported preview size and detailed pagination options, pending resource, UI and usability validation. The approved preview default remains 100 records. [R16](R16-performance-and-scalability.md#configuration-and-defaults)

Decisions 42–45 resolve the profiling counts and denominators. See the [R03 resolution](#r03-product-decision-resolution).

## Open R04–R10 decisions

- [R05, R08, R09 and R11 — Preparation implementation](R11-reconciliation-engine.md#open-technical-decisions). Choose the physical placement of data-dependent checks and the preview preparation cache, invalidation and verified reuse mechanisms.
- [R07 — Key recommendations and metrics](R07-key-selection-and-validation.md#open-technical-decisions). Define the recommendation algorithm and practical composite-key search limits. [Decision 49](#decision-49--original-and-prepared-key-diagnostics) defines populations, units and stages.
- [R10 and R11 — Keyless implementation](R11-reconciliation-engine.md#open-technical-decisions). Qualify resource use of the headless signature implementation and original-order attribution at representative scale. Decision 53 governs null equality in initial identical-first matching.

## Open R11–R14 decisions

- [R14 — Physical export schemas](R14-report-generation-and-export.md#open-technical-decisions). Define field names, wide and long schemas, JSON schema and versioning, and format-specific representations of undefined metrics. Verify physical multiline references under decision 37.

## Open R15–R18 decisions

- [R15 — Configuration portability contract](R15-configuration-persistence.md#open-technical-decisions). Define the JSON schema, version and migration conventions, supported versions, and template metadata. Approved compatibility behavior is recorded in [Decisions 46–48](#m-03-resolution).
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
| 7. Excluded comparison columns as reconciliation keys | Whether ordinary comparison exclusions affect reconciliation or deduplication roles was open. | A valid mapped pair retains its selected reconciliation key role and applicable key policies when excluded from ordinary comparison and cell statistics. Decision 50 extends role independence to deduplication and ordering. [R06](R06-column-mapping.md#business-rules) |
| 8. Default conversion failure policy | Both policies were supported and no default had been approved. | Strict blocking is the default, with actionable diagnostics and revalidation before retry. Report and continue is available by explicit selection. Apply mode-specific processing under decisions 10–11 and stage-based primary outcomes under decision 18. Physical eligibility and diagnostic representation remain open. [R09](R09-data-normalization.md#configuration-and-defaults) |
| 9. Identical-first duplicate matching | The role of normalization and comparison rules in identifying initially identical records was open. | Match initial occurrences using exact equality of applicable normalized comparison values within each key group. Apply rounding and tolerances only after unambiguous pairing. Decision 53 resolves null semantics. Physical occurrence attribution remains a design concern. [R08](R08-duplicate-handling.md#business-rules) |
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
| 26. M-02 — Empty datasets and Excel formula caches | Empty and header-only ingestion, zero-record reconciliation and missing-cache treatment required product-owner resolution. | Resolved by explicit product-owner approval. See the [consolidated resolution](#m-02-resolution). |
| 27. Native Excel values and display metadata | R02 review discussion D1. | Product-owner approved. See [decision 27](#decision-27--native-excel-values-and-display-metadata). |
| 28. Excel error ingestion policy | R02 review discussion D2. | Product-owner approved. See [decision 28](#decision-28--excel-error-ingestion-policy). |
| 29. Merged Excel cells | R02 review discussion D3. | Product-owner approved. See [decision 29](#decision-29--merged-excel-cells). |
| 30. Special Excel formulas | R02 review discussion D4. | Product-owner approved. See [decision 30](#decision-30--special-excel-formulas). |
| 31. Delimited encodings and BOMs | R02 review discussion D5. | Product-owner approved. See [decision 31](#decision-31--delimited-encodings-and-boms). |
| 32. Automatic and manual delimiter selection | R02 review discussion D6. | Product-owner approved. See [decision 32](#decision-32--automatic-and-manual-delimiter-selection). |
| 33. Strict configurable quote and escape grammar | R02 review discussion D7.1. | Product-owner approved. See [decision 33](#decision-33--strict-configurable-quote-and-escape-grammar). |
| 34. Delimited empty-field and string fidelity | R02 review discussion D7.2. | Product-owner approved. See [decision 34](#decision-34--delimited-empty-field-and-string-fidelity). |
| 35. Explicit ingestion and applied revisions | R02 review discussion D8. | Product-owner approved. See [decision 35](#decision-35--explicit-ingestion-and-applied-revisions). |
| 36. Positional scope and empty-row order | R02 review discussion D9. | Product-owner approved. See [decision 36](#decision-36--positional-scope-and-empty-row-order). |
| 37. Complete original and ingested record lineage | R02 review discussion D10. | Product-owner approved. See [decision 37](#decision-37--complete-original-and-ingested-record-lineage). |
| 38. Downstream classification of preserved Excel errors | R02 review discussion D11. | Product-owner approved. See [decision 38](#decision-38--downstream-classification-of-preserved-excel-errors). |
| 39. Physically blank delimited records | R02 implementation discussion D12. | Product-owner approved. See [decision 39](#decision-39--physically-blank-delimited-records). |
| 40. Decoded NUL rejection | R02 implementation discussion D14. | Product-owner approved. See [decision 40](#decision-40--decoded-nul-rejection). |
| 41. Typed Excel errors in the header | R02 implementation discussion D13. | Product-owner approved. See [decision 41](#decision-41--typed-excel-errors-in-the-header). |
| 42. D15: Null and Excel error statistics | R03 implementation discussion D15. | Product-owner approved. See [decision 42](#decision-42--null-and-excel-error-statistics). |
| 43. D16: Distinct count and percentage | R03 implementation discussion D16. | Product-owner approved. See [decision 43](#decision-43--distinct-count-and-percentage). |
| 44. D17: Duplicate row counting | R03 implementation discussion D17. | Product-owner approved. See [decision 44](#decision-44--duplicate-row-counting). |
| 45. D18: Special records in duplicate profiling | R03 implementation discussion D18. | Product-owner approved. See [decision 45](#decision-45--special-records-in-duplicate-profiling). |
| 46. Missing expected worksheet | R15 compatibility and R04 configuration decision D19. | Product-owner approved. See [decision 46](#decision-46--missing-expected-worksheet). |
| 47. Changed input file format | R15 compatibility and R04 configuration decision D20. | Product-owner approved. See [decision 47](#decision-47--changed-input-file-format). |
| 48. Inactive mode-specific and format-specific settings | R15 compatibility and R04 configuration decision D21. | Product-owner approved. See [decision 48](#decision-48--inactive-mode-specific-and-format-specific-settings). |
| 49. Original and prepared key diagnostics | R07 product decision D22, Option A. | Product-owner approved. See [Decision 49](#decision-49--original-and-prepared-key-diagnostics). |
| 50. Independent preparation roles | D23, Option A. | Product-owner approved. See [Decision 50](#decision-50--independent-preparation-roles). |
| 51. Typed Excel errors in deduplication | D24, Option A. | Product-owner approved. See [Decision 51](#decision-51--typed-excel-errors-in-deduplication). |
| 52. Missing deduplication key components | D25, Option A. | Product-owner approved. See [Decision 52](#decision-52--missing-deduplication-key-components). |
| 53. Null equality in identical-first matching | D26, Option A. | Product-owner approved. See [Decision 53](#decision-53--null-equality-in-identical-first-matching). |

| 54. Global activation and overrides | R09 readiness discussion, Option A. | Product-owner approved. See [Decision 54](#decision-54--global-activation-and-overrides). |
| 55. Unicode, whitespace and transformation order | R09 readiness discussion, Option A. | Product-owner approved. See [Decision 55](#decision-55--unicode-whitespace-and-transformation-order). |
| 56. Exact numeric conversion | R09 readiness discussion, Option A. | Product-owner approved. See [Decision 56](#decision-56--exact-numeric-conversion). |
| 57. Temporal conversion | R09 readiness discussion, Option A. | Product-owner approved. See [Decision 57](#decision-57--temporal-conversion). |
| 58. Boolean conversion | R09 readiness discussion, Option A. | Product-owner approved. See [Decision 58](#decision-58--boolean-conversion). |

| 59. Configurable rounding convention, scale and carry | D32 Option C. | Product-owner approved. See [Decision 59](#decision-59--configurable-rounding-convention-scale-and-carry). |
| 60. Domain-specific temporal semantics | D33 Option A. | Product-owner approved. See [Decision 60](#decision-60--domain-specific-temporal-semantics). |
| 61. Exact tolerance parameter bounds | D34 Option A. | Product-owner approved. See [Decision 61](#decision-61--exact-tolerance-parameter-bounds). |
| 62. Strict handling of preserved Excel errors | D35 Option A. | Product-owner approved. See [Decision 62](#decision-62--strict-handling-of-preserved-excel-errors). |
| 63. Independent execution status and warnings | D36 Option A. | Product-owner approved. See [Decision 63](#decision-63--independent-execution-status-and-warnings). |
| 64. Column outcomes and Configurable acceptance | D37 Option A, clauses 1–5. | Product-owner approved. [Decision 64](#decision-64--column-outcomes-and-configurable-acceptance) closes M-01. |
| 65. Overall Unmatched Rate | D38 Option A. | Product-owner approved. See [Decision 65](#decision-65--overall-unmatched-rate). |
| 66. Result investigation design and defaults | Approved corrective design and mode-specific defaults. | Product-owner approved. See [Decision 66](#decision-66--result-investigation-design-and-defaults). |
| 67. Export and reporting | Approved R14 experience and policies. | [Decision 67](#decision-67--r14-export-and-reporting) |
| 68. Remaining release sequence | Complete R18 before R16 and R17 qualification. | [Decision 68](#decision-68--remaining-release-sequence) |

### M-02 resolution

- **Completely blank inputs.** Zero-byte uploads fail R01 selection. Reject a delimited input or Excel worksheet during R02 ingestion if neither usable column structure nor records remain after configured parsing and existing empty-row and empty-column rules. Keep originals for retry and give side-specific guidance to correct settings, choose another worksheet where applicable, or replace the input. Require successful ingestion of both sides.
- **Header-only inputs.** When structural validation succeeds and usable headers remain, ingest zero records with the schema preserved and issue a non-blocking warning. Allow ordinary schema, mapping, configuration and execution validation. Unavailable inference evidence stays distinct from incompatible types. Do not fabricate rows or infer unsupported types.
- **Zero-record reconciliation.** Apply the [R11 scenarios](R11-reconciliation-engine.md#empty-comparison-population) to key-based, row-position and keyless modes. Existing eligibility, validation and classification rules apply. A successful run has status `SUCCESS_WITH_WARNINGS`. Strict returns `FAIL` and Informational returns `NOT_EVALUATED`. Existing denominator and machine-readable metric-state rules apply. Configurable acceptance follows Decision 64.
- **Missing Excel caches.** Cached-value mode remains the default. A missing formula cache within effective ingestion scope blocks that side, with dataset, worksheet and cell diagnostics. Preserve the original. Offer recalculation and saving before re-upload, or explicit formula-text mode when comparing expressions is appropriate. Never execute formulas, switch modes automatically, or substitute a genuine null for missing cache evidence. Warn that available caches may be stale. Formula-text mode does not fail solely for missing cache evidence; other validators apply.

The M-02 product gate is closed. R02 must still prove reliable cache detection, including distinguishing unavailable cached results from genuinely empty calculated values. An openpyxl `data_only` value of `None` alone is insufficient. No implementation or runtime acceptance is claimed here.

### R02 product decision resolution

Discussion references D1–D11 map to decisions 27–38 as recorded above. D7.1 and D7.2 have separate entries because grammar and value semantics have independent verification obligations. These policies complement Decision 26. Implementation and verification are pending.

#### Decision 27 — Native Excel values and display metadata

Preserve native stored values and kinds, including relevant date/time and workbook epoch evidence. Retain display formats separately. Numeric 123 displayed as 00123 stays numeric, while text 00123 stays text. Percent and rounding formats do not alter values or precision. Do not coerce mixed kinds to text. Verify exact numeric fidelity and supported representations.

#### Decision 28 — Excel error ingestion policy

Reject actual Excel errors by default. Explicit opt-in preserves the typed error code and original cell lineage with non-blocking warnings, without dropping records or replacing values with null. Distinguish literal error-looking strings and genuine nulls. Rejection identifies dataset, worksheet, cell and error type and preserves the original for correction or retry. Apply this policy to errors in available formula caches. Decision 26 governs missing caches and decision 38 governs downstream handling.

#### Decision 29 — Merged Excel cells

Allow merged ranges, preserve the stored anchor and genuinely absent members as null, and retain range metadata with non-blocking warnings for relevant merges. Never expand or forward-fill values or automatically combine multi-level headers. Apply existing column naming and header validation. Diagnose unexpected stored non-anchor values explicitly as unsupported or inconsistent without silently dropping them. Explicit expansion is deferred.

#### Decision 30 — Special Excel formulas

Keep cached values as default and formula text as explicit alternative. In cached mode read stored results, enforce decision 26 on missing caches and block when required cache interpretation is indeterminate. Apply decision 28 to actual cached errors. In formula-text mode preserve ordinary expressions, reliably reconstruct supported shared expressions, preserve array anchor expressions and ranges, and retain stored values and identifiable relationship evidence for array/spill members without inventing formulas. A missing cache alone does not block reliable formula-text ingestion. Preserve formula metadata, reject unreliable required interpretations with dataset, worksheet and cell guidance, and verify ordinary, shared, array, dynamic spill and other supported types independently. Never calculate, fabricate results, switch modes automatically or claim universal compatibility.

#### Decision 31 — Delimited encodings and BOMs

Support UTF-8, UTF-8 with BOM, UTF-16 LE/BE, UTF-32 LE/BE, Windows-1252, ISO-8859-1 and ASCII. With no explicit choice use a recognized BOM and tell the user, otherwise default to UTF-8. A compatible explicit choice proceeds and a conflicting recognized BOM blocks. Use the explicit choice without a BOM, strip recognized BOM bytes, and decode strictly without replacement, fallback or probabilistic guessing. Preserve per-side settings and originals, permit retry without re-upload and record effective encoding and BOM evidence. R01 must admit supported BOM-less Unicode candidates while still rejecting unsupported binary input.

#### Decision 32 — Automatic and manual delimiter selection

Default to automatic detection only when supported by reliable evidence from complete logical records under the configured quote and escape grammar. Require explicit selection on ties or insufficient evidence. Support reliably identified single-column inputs and explicit None / Single-column, common and validated custom delimiters. File suffix alone cannot resolve the delimiter and parse failure cannot silently switch it. Manual selection may override even a confident result, including after ingestion. Apply only to the affected side, retain originals, revalidate dependencies and stale retained results only when changed settings are applied. Track detected and effective delimiter separately and record automatic/manual method. Detection and confidence are subject to engineering verification.

#### Decision 33 — Strict configurable quote and escape grammar

Default to enabled quoting, double quote, enabled doubled-quote escaping and no escape character. Allow changing these options and disabling quoting. Accept valid quoted delimiters, escaped quotes, and embedded newlines, and literal quotes with quoting disabled. Reject unclosed quotes, unexpected quotes in unquoted fields, unexpected text after closing quotes, invalid escapes and inconsistent effective widths. Never repair, skip, truncate, pad or reinterpret malformed records. Keep independent settings and retry against originals. Verify actual grammar beyond built-in strict mode.

#### Decision 34 — Delimited empty-field and string fidelity

An unquoted empty field is a genuine null, a quoted empty field is an empty string, and missing fields in an inconsistent record are malformed. Preserve whitespace, literal null-like tokens, leading zeros and numeric-, date- or boolean-looking strings. Do not trim, normalize nulls, or coerce values during ingestion. R03 leaves originals unchanged and R09 owns explicit normalization and type conversion. Qualify the parser on both empty-field forms.

#### Decision 35 — Explicit ingestion and applied revisions

Upload selects and validates only. Initial parsing uses Ingest Data. Edits create per-side drafts that can be discarded. Apply & Re-ingest applies changes and parses the affected original only. Reconciliation is blocked while drafts are unapplied, but a draft neither changes the current dataset nor stales its retained result. Applying changes invalidates dependent profiling and validation and makes retained results stale. Replacement, removal or worksheet change invalidates the affected dataset. Guard active requests and stale completion using exact selection and applied revisions. Reruns never trigger ingestion. Failed re-ingestion cannot use an older version for a new run. Preserve originals and existing retention rules.

#### Decision 36 — Positional scope and empty-row order

Identify records and original lineage, resolve the configured header, exclude pre-header records, exclude positional trailing footer records, validate the effective dataset, remove completely empty data rows if configured, resolve columns and publish. Excel uses worksheet rows and delimited text uses logical records. Empty records count toward the footer. Only records whose values are genuinely null are empty. Explicit empty strings, whitespace, zero, false, literal null-like text and preserved errors prevent empty-row removal. Check missing formula caches in effective scope before empty-row removal. Reject invalid positions with guidance. Existing naming, named-column retention and decision 26 apply. Structural failures that prevent reliable record identification cannot be bypassed by exclusions. Keep the existing malformed-record blocker.

#### Decision 37 — Complete original and ingested record lineage

Keep one-based positions, dataset side, original filename, version-scoped record ID and ingested row for both formats. Delimited records also retain original logical record number and physical start/end lines. Excel records retain exact worksheet name and original row. Keep lineage separate from user columns. Keep original locators unchanged through exclusion, normalization, deduplication, sorting and filtering. Re-ingestion creates a new version and scoped identities. Investigation and reports retain original references. Give reliable spans in diagnostics and omit exact locations that cannot be established. Verify supported encodings and line endings.

#### Decision 38 — Downstream classification of preserved Excel errors

Use EXCEL_CELL_ERROR as a distinct reason in the existing data-quality framework. Actual errors never match, even equal codes, and cannot be cured through normalization, rounding or tolerance. Apply invalid-key policy for reconciliation keys and signature conversion-failure policy in keyless mode. Under applicable continuation policy a compared non-key paired failure uses CONVERSION_ERROR, extends that outcome’s meaning to this failure, and remains an eligible comparison unit. Side-only records retain their primary outcome with secondary diagnostics. Excluded columns report quality information without independently affecting comparison or Strict acceptance unless used by another active operation. Reject errors as identical-first evidence. Preserve original error values and locations, stage precedence, existing eligibility and strict validation. Strict acceptance fails when errors affect reconciliation. Any active-operation case beyond existing applicable policy requires owner resolution before its implementation.

#### Decision 39 — Physically blank delimited records

Identify a completely blank logical record as a separate representation. Resolve original positions and the configured header and footer before applying the empty-row policy. Remove physically blank data records when that policy is enabled. When disabled, materialize an all-null record at the established dataset width and preserve both original logical and physical lineage and the physical-blank marker. Preserve the distinction from explicitly represented all-null records. This is the sole short-width exception for physically blank records. Ordinary short and long records remain malformed. A blank physical line inside a quoted field is part of the field. Blank rows cannot establish a usable schema.

#### Decision 40 — Decoded NUL rejection

Reject actual decoded U+0000 regardless of encoding. Distinguish raw zero bytes in valid wide encodings from decoded NUL. Do not strip, replace or normalize decoded NUL. Give corrective guidance and report only reliable original locations. Preserve admitted uploaded bytes for retry or replacement and keep binary signature safeguards.

#### Decision 41 — Typed Excel errors in the header

An actual typed Excel error in the configured header row blocks ingestion under either Excel error policy. Report the affected dataset, worksheet and cell, and guide users to correct the workbook, choose a different header row or ingest without a header. Never turn a typed error into a generated or textual label. Literal text resembling an Excel error follows ordinary header validation. Preserve-error mode remains available for ordinary data cells.

### R03 product decision resolution

#### Decision 42 — Null and Excel error statistics

Profile original ingested values without normalization. Count only genuine parsed nulls as nulls and report typed Excel errors separately. Empty strings, whitespace, zero, Boolean false and literal null-like or error-like strings remain ordinary non-null values. Use the total ingested record count for both percentages. For zero records, counts are zero and percentages are N/A. Preserve original values and native kinds.

#### Decision 43 — Distinct count and percentage

Exclude genuine nulls and typed Excel errors from both the distinct count and the eligible population. Divide distinct eligible values by total eligible values and multiply by 100. Empty strings, whitespace and literal null-like or error-like strings participate normally. Compare strings case-sensitively. Numeric values and their string representations are distinct, while numerically equivalent original numeric values such as 123 and 123.00 are equal. Ignore display formatting, equivalent lexical representations, internal identifiers and lineage. Apply no normalization, rounding or tolerance. An empty eligible population has distinct count zero and percentage N/A.

#### Decision 44 — Duplicate row counting

Count excess duplicate occurrences beyond the first occurrence of each identical eligible row across all ingested data columns. Use kind-aware equality of original values across the full dataset. Exclude internal IDs, row positions, lineage and display formatting from equality. Profiling preserves every original, its order and its values. Header-only inputs have zero duplicates. Duplicate group and duplicate-affected record counts, key-based statistics and deduplication strategies remain in R08.

#### Decision 45 — Special records in duplicate profiling

Exclude rows containing a typed Excel error from duplicate counting and report their record count separately. Literal error-like strings participate. Genuine nulls are equal to genuine nulls. Retained physically blank records and explicitly all-null records are equal when their ingested values are equal. Preserve physical representation and lineage. Duplicate count equals eligible row count minus distinct eligible row count. These rules govern R03 profiling. R08 and R11 retain their matching policies.

### M-03 resolution

The product owner approved Decisions 46–48. The mandatory configuration implementation gate is satisfied. R15 owns the portable workflows and their acceptance fixtures.

#### Decision 46 — Missing expected worksheet

Accept a structurally valid import as an unresolved draft and preserve all other settings. Without an upload, keep the expected worksheet and await a file. Bind by exact worksheet identity when present. A missing expected worksheet blocks reconciliation. Let the user explicitly select an alternative in the current workbook or replace the workbook. Confirm any differently named worksheet explicitly, including a sole worksheet in a replacement. Allow repeated replacements while retaining the import. Bind the expected worksheet normally if a replacement contains it. Explain invalid replacements and allow retry. Apply Decision 47 for a different supported format. Invalidate the superseded dataset, profile and dependent validation on the affected side, preserve the other side, and require applicable ingestion and configuration revalidation.

#### Decision 47 — Changed input file format

Detect an expected-format mismatch while retaining the imported configuration. Let users replace the file with the expected format or explicitly confirm remapping to the uploaded supported format. Review the newly applicable parsing settings and preserve applicable common settings subject to review and validation. Preserve mode, mappings, keys, duplicate handling, normalization, comparison rules and acceptance settings, and revalidate them against the newly ingested data. Preserve inactive format-specific settings under Decision 48. Apply to Excel-to-delimited, delimited-to-Excel and relevant supported delimited-format changes. Never silently rewrite the expected format, remap columns, substitute worksheets, change parsing semantics or bypass validation. Keep the opposite dataset and configuration intact. Block reconciliation until required validations pass.

#### Decision 48 — Inactive mode-specific and format-specific settings

Active settings participate in applicable validation and execution. Preserve genuinely inapplicable settings as dormant, including keyed choices in row-position or keyless mode and Excel-specific parse settings in delimited mode. Dormant settings have no effect on reconciliation, readiness or result calculations. Restore applicable settings on activation and revalidate against current inputs and rules. Defer dormant dataset-dependent checks until activation. Preserve conflicting rules as incompatible with actionable blocking diagnostics and require correction. Numeric or temporal tolerances and disabled null equality remain incompatible in keyless mode. Future R15 portable configuration preserves active and dormant settings and structurally validates both, including version and security checks. Reject invalid dormant settings under existing validation policies. Existing unsupported-field and version policies apply. Exclude data, session-specific internal identifiers, credentials and other prohibited information.

### Decision 49 — Original and prepared key diagnostics

The product owner approved D22 Option A. Comparison Setup reports exact original diagnostics before normalization, conversion and deduplication. Keep this evidence separate from effective prepared-key evidence under R08/R09/R11. Original diagnostics support selection and recommendations.

Count all ingested records per side. A genuine null or typed Excel error in any selected component makes the whole ordered tuple invalid for original diagnostics. Count null-bearing and Excel-error-bearing records separately and count their union once. Eligible original records exclude that union. Empty strings, whitespace, zero, False and literal null-like or error-like strings remain ordinary values. Preserve kind-aware original equality without normalization, coercion or conversion.

Report distinct eligible tuples, distinct divided by eligible records, singleton-key records and singleton divided by eligible records. Express both ratios as percentages and display zero denominators as N/A. Count duplicate groups, all eligible records in those groups and occurrences beyond each group's first record separately. Count common distinct tuples by intersection and source-only and target-only tuples by set difference. If exposed, occurrence overlap sums the minimum of the two frequencies for each common tuple and is labelled as occurrences. Final matches and eligibility use prepared evidence.

Use exact full-population diagnostics on actual ordered tuples for both datasets. Search bounded deterministic single and composite candidates, disclose coverage and limits, and require explicit selection. Ranking and practical caps are engineering choices. Reject over-budget work explicitly.

## Open audit findings

| Finding | Affected requirements | Open issue | Resolution stage |
| --- | --- | --- | --- |
| M-05 | R10, R12, R17, R18 | Locate discoverable controls for acceptance thresholds, ANY/ALL tolerance, and raw CSV opt-in. | UI design |
| M-07 | R03, R05, R11, R12 | Define the acceptance evaluation handoff and ownership of inferred type information when detailed profiling is optional. | Architecture |

H-01 through H-04 are resolved as product decisions 17–20. L-01 is corrected in R09-BR-005 and decision 8. Decisions 21–23 resolve M-04, M-06 and L-02. Physical retention, clearing enforcement and export encoding remain subject to implementation validation. M-05 is addressed in UI design and M-07 in logical architecture. Decision 64 resolves M-01. Decisions 46–48 resolve M-03. M-02 is resolved by decision 26. Decisions 27–41 record the approved R02 policies. Decision 41 resolves D13 for Excel error-valued headers. Pending technical work and narrowly scoped escalation conditions are recorded in [R02 decision and technical follow-through](../architecture/implementation-readiness.md#r02-decision-and-technical-follow-through). R01 selection evidence is recorded in the [traceability matrix](traceability-matrix.md#r01-selection-evidence).

## Product owner review

- Review unresolved compatibility, validation, deployment and usability details across the documented requirements.
- Clarify the boundaries between comparison modes, including how validation and conversion errors affect each mode and its acceptance evaluation.
- Performance and report limits require validation. Confirm measurable targets and the conditions under which they will be evaluated.

### R08 product decision resolution

#### Decision 50 — Independent preparation roles

The product owner approved D23 Option A. Ordinary comparison, reconciliation keys, deduplication keys and ordering are independent roles. Explicitly selected mapped or unmatched columns may be used for side-local deduplication and ordering despite ordinary comparison exclusion. Preserve version-bound identities and revalidate active roles. Active-role quality checks still apply. Ordinary exclusions remain outside ordinary comparison metrics.

#### Decision 51 — Typed Excel errors in deduplication

The product owner approved D24 Option A. Typed Excel errors never establish exact duplicate equality. Diagnostic-only findings do not independently block preparation. Active deduplication errors block under Strict. Under Report and continue, preserve error-bearing exact-record candidates, affected deduplication-key records and entire groups affected by required ordering errors. Process unaffected groups when permitted. Preserve lineage and original errors, never substitute nulls, strings or fabricated ordering operands, and independently validate survivors during reconciliation.

#### Decision 52 — Missing deduplication key components

The product owner approved D25 Option A. A genuine null in any active single or composite deduplication key component makes the record ineligible for grouping at the applicable original or normalized stage. Strict blocks preparation. Report and continue preserves those records with a distinct missing-key diagnostic. Exact-record null equality and configurable ordering null behavior are preserved.

#### Decision 53 — Null equality in identical-first matching

The product owner approved D26 Option A. In R11, initial identical-first matching uses exact normalized ordinary comparison values and respects applicable ordinary null equality. Nulls with equality disabled, typed Excel errors and failed conversions cannot establish initial identity. Do not apply rounding or tolerances to initial identity. Preserve deterministic occurrence attribution, unambiguous residual pairing and unresolved-group handling.

### R09 product decision resolution

#### Decision 54 — Global activation and overrides

The product owner approved Option A.

- All optional destructive normalization operations are disabled by default.
- Explicitly enabled global operations apply to compatible columns participating in any active processing role, including ordinary-excluded reconciliation keys, deduplication keys and ordering columns.
- Each column-level operation independently supports Inherit, Override and Disable.
- Column overrides replace only the corresponding global operation.
- Explicit type conversions must not be inferred or silently activated.
- Global null-token rules require explicit activation and support column-level inheritance, replacement or disable.
- Preserve dormant configurations and revalidate them upon activation.
- Display effective normalization settings and invalidate affected preparation previews when applicable settings change.
- Preserve original values and lineage.

#### Decision 55 — Unicode, whitespace and transformation order

The product owner approved Option A.

- Support NFC, NFD, NFKC and NFKD Unicode normalization.
- Support uppercase, lowercase and Unicode casefold with deterministic, locale-independent semantics.
- Use documented Unicode whitespace semantics. Do not silently remove characters outside the supported whitespace definition.
- Support independent trimming and mutually exclusive collapse-whitespace or remove-all-whitespace operations.
- Match configured literal null tokens against original values by default.
- Support explicitly selected transformed-token matching, applying consistent transformations to values and configured tokens.
- Empty-string and whitespace-only null recognition must be explicitly configurable.
- Apply this fixed processing order:
  1. Original value and lineage.
  2. Genuine null and typed Excel error checks.
  3. Original null-token matching when selected.
  4. Unicode normalization.
  5. Trim whitespace.
  6. Collapse or remove whitespace.
  7. Case normalization.
  8. Transformed null-token matching when selected.
  9. Explicit type conversion.
  10. Prepared value and provenance.
- Preserve distinguishable genuine null, normalized null, typed Excel error and conversion failure states.
- Do not introduce rounding or tolerance evaluation.

#### Decision 56 — Exact numeric conversion

The product owner approved Option A.

- Numeric conversion requires explicit type selection.
- Support exact Integer and Decimal conversion.
- Support configurable decimal and grouping separators, including Western and Indian grouping conventions.
- Validate separator placement and numeric grammar before conversion.
- Use an exact bounded numeric domain with maximum precision 38, maximum scale 38 and maximum integer digits 38, subject to lossless representability.
- Scientific notation requires explicit activation.
- Permit lossless Integer conversion of mathematically integral values when their syntax is enabled.
- Reject malformed syntax, non-finite values, overflow and unsupported precision.
- Never implicitly round, truncate, substitute zero/null or lose precision.
- Choose and document appropriate physical representation, exponent bounds and numeric lexeme safety limits.
- Supply exact typed operands to downstream preparation, deduplication and reconciliation contracts.

#### Decision 57 — Temporal conversion

The product owner approved Option A.

- Temporal conversion requires explicit activation.
- Support Date and Datetime target types.
- Automatic detection uses a documented, bounded set of supported formats and accepts only unambiguous interpretations.
- Allow mixed unambiguous formats and report format variations.
- Ambiguous interpretations require explicit formats.
- Support independent source and target format configurations.
- Explicit formats must not silently fall back to automatic detection.
- Distinguish timezone-naive local datetimes from timezone-aware instants.
- Require explicit source timezone information when converting naive datetimes to instants.
- Support named IANA timezones and valid explicit offsets.
- Use UTC as the default instant normalization timezone, with configurable alternatives.
- Never silently use the machine's local timezone.
- Reject ambiguous or nonexistent local times during timezone localization. Defer configurable DST disambiguation policies.
- Perform applicable timezone conversion before explicitly requested date-only extraction.
- Support lossless microsecond precision. Additional fractional trailing zeros may be accepted when no significant precision is lost.
- Never implicitly round or truncate significant temporal precision.

#### Decision 58 — Boolean conversion

The product owner approved Option A.

- Boolean conversion requires explicit type selection.
- Native Boolean values retain their Boolean meaning.
- Support independent True and False token sets.
- Provide opt-in Standard Boolean, Binary, Yes/No, Y/N and custom token configurations.
- Use case-sensitive matching by default, with explicit case-insensitive matching available.
- Reject overlapping effective token sets as a blocking configuration error, accounting for applicable transformations and case matching.
- Evaluate Boolean conversion after applicable string normalization and null recognition.
- Support explicit, type-aware numeric-to-Boolean mappings.
- Reject unrecognized values without generic truthiness, fallback or silent null substitution.

### R10 product decision resolution

#### Decision 59 — Configurable rounding convention, scale and carry

The product owner approved D32 Option C.

- Rounding is disabled by default.
- When enabled, support Half-even and Half-away-from-zero rounding conventions.
- Half-even is the default convention.
- Support integer decimal scales from 0 through 38 inclusive.
- Negative decimal scales are not supported.
- Preserve original and normalized values independently of derived rounded values.
- Preserve exact derived arithmetic results, including differences and rounding carry exceeding the approved input precision domain.
- Do not reject valid input operands solely because an intermediate or derived result requires wider precision.
- Tolerance evaluation always uses unrounded normalized operands.
- Rounding is prohibited for reconciliation keys and identical-first duplicate matching.
- Deterministic rounding is permitted for keyless multiset signatures.
- Include the effective rounding convention, scale and derived values in applicable rule explanations.

This decision explicitly differs from E0039's recommendation of fixed half-even rounding. Implement the approved configurable convention.

#### Decision 60 — Domain-specific temporal semantics

The product owner approved D33 Option A.

- Date pairs use whole calendar-day differences.
- Timezone-naive Datetime pairs use wall-clock differences.
- Timezone-aware Datetime pairs use actual elapsed time in UTC.
- One day of tolerance for Datetime values represents exactly 24 hours in the applicable arithmetic domain.
- Equivalent instants expressed using different timezone offsets must compare as semantically equal.
- Mixed temporal domains require explicit compatible R09 conversion.
- Do not introduce implicit timezone assumptions or conversions.
- Preserve R09 temporal conversion behavior, precision, original values and provenance.
- Defer calendar-aware instant comparison and configurable calendar arithmetic.

#### Decision 61 — Exact tolerance parameter bounds

The product owner approved D34 Option A.

- Absolute and relative numeric tolerance thresholds must be nonnegative, finite and exactly representable within Decision 56's approved numeric input domain.
- Zero thresholds are valid.
- Relative tolerance has no separate 100% maximum.
- Temporal thresholds must be nonnegative and exactly representable in the applicable temporal domain.
- Date tolerance uses whole calendar days.
- Datetime tolerance supports fractional units only when exactly representable at microsecond precision.
- Reject unsupported precision, negative thresholds, non-finite values and malformed configurations.
- Do not silently round, truncate or substitute invalid thresholds.
- Invalid active rule configurations are blocking validation errors under both Strict and Report and continue policies.
- Physical arithmetic representation and bounded resource safeguards remain engineering decisions, provided exact approved semantics are preserved.

### R11 product decision resolution

#### Decision 62 — Strict handling of preserved Excel errors

The product owner approved D35 Option A. Under Strict conversion failure policy, a preserved typed Excel error in an active ordinary comparison column blocks during preparation with `VALIDATION_FAILED`, regardless of explicit conversion. Successful ingestion with preservation does not establish eligibility. Report and continue preserves originals and uses the existing primary and secondary outcome rules. Keep the typed error, original value, identity, lineage and diagnostics distinct from conversion failures, both null states and literal text. An excluded column without another active role does not independently block. Active reconciliation-key, deduplication-key and ordering roles retain their approved policies. Never substitute a value for an actual error. See [R11-BR-003](R11-reconciliation-engine.md#business-rules).

#### Decision 63 — Independent execution status and warnings

The product owner approved D36 Option A. Successful execution with actionable nonblocking warnings uses `SUCCESS_WITH_WARNINGS`. Successful execution without them uses `SUCCESS`. Invalid-key exclusions, approved nonblocking unresolved duplicate handling, continued conversion failures, active preserved Excel errors, valid header-only inputs, actionable schema differences and applicable positional-alignment warnings generate warnings. Ordinary discrepancies, side-only outcomes, rule-based matches, successful intentional deduplication and explicit exclusions do not independently generate warnings. Preserve other approved warning requirements and keep informational evidence separate.

Blocking validation uses `VALIDATION_FAILED`, technical failure uses `FAILED`, and `CANCELLED` applies only where supported. Unsuccessful attempts publish neither a new authoritative result nor a newly evaluated verdict. Prior successful results remain subject to approved retention and capacity. Warning codes, representation and aggregation are engineering choices. See [R11-BR-008–009](R11-reconciliation-engine.md#business-rules).

### Decision 64 — Column outcomes and Configurable acceptance

The product owner approved D37 Option A for all five clauses, resolving M-01.

1. **Column denominator.** Each included ordinary mapping uses every evaluated pair, including error cells, as the common denominator. Value and null mismatches are ordinary mismatches. Conversion-error cells are separate. Unmatched records and preprocessing exclusions contribute no cells. Other cells retain their own outcomes when a pair has a conversion error. Zero pairs make rates undefined. Keyless ordinary column metrics are inapplicable. Eight matches, one mismatch and one error yield 80%, 10% and 10%. A positive all-error population yields 100% error. There is no unrelated combined conversion percentage.
2. **Optional thresholds.** Numeric thresholds have no implicit defaults. Preserve omitted and explicit zero separately in the effective configuration and portable settings. Evaluate all applicable configured thresholds with AND logic. Show omissions as not configured. Allowing quality exclusions defaults to No.
3. **Undefined metric.** A configured applicable criterion with undefined evidence fails explicitly, with a reason and the original metric state. Continue evaluating all other criteria. Never substitute a numeric value.
4. **Inapplicable criterion.** Retain dormant thresholds and report their inapplicability. Skip them in the conjunction and restore and revalidate them upon return to an applicable mode. Preserve them for R15. Inapplicability is a separate outcome from passing.
5. **Final verdict.** Evaluate and store every criterion outcome. A violated quality guard, undefined applicable configured metric, or violated applicable threshold yields FAIL, in that precedence order. When no applicable numeric threshold exists and the guard is satisfied, return NOT_EVALUATED with a reason. With at least one applicable numeric threshold and all applicable criteria satisfied, return PASS. Empty or dormant numeric settings do not block execution. A quality-only policy capable of passing is outside scope.

This decision preserves the independence of execution status, acceptance verdict and retained result publication under Decision 63. See [R11](R11-reconciliation-engine.md#metric-formulas), [R12](R12-results-dashboard.md#business-rules), [R14](R14-report-generation-and-export.md#business-rules) and [R15](R15-configuration-persistence.md#functional-requirements).

### Decision 65 — Overall Unmatched Rate

The product owner approved D38 Option A. For key-based and row-position comparison, divide source-only plus target-only records by evaluated pairs plus source-only and target-only records. Evaluated pairs include retained conversion-error pairs. For keyless comparison, divide source plus target surplus occurrences by matched occurrences plus both surplus counts. Multiply by 100 and use exact arithmetic. Defined zero and an undefined zero denominator remain distinct. Quality exclusions and intentionally deduplicated originals are outside the overall units. Display the label **Overall Unmatched Rate** and present undefined as `N/A`. Overall match-rate definitions and the approved acceptance thresholds are unchanged.

[R11 metric formulas](R11-reconciliation-engine.md#metric-formulas) · [R12 summary](R12-results-dashboard.md#functional-requirements) · [R13](R13-detailed-mismatch-analysis.md)

### Decision 66 — Result investigation design and defaults

The product owner approved five investigation sections and shared interactions. Paired modes open Column Analysis with mismatches prioritized, with a consolidated cell view across selected mappings and access to all columns. Record Analysis initially shows mismatched records and mismatched columns within an inspected pair. It also supports looking up all applicable paired outcomes. Keyless opens Group Analysis with occurrence attribution and an explanation of ordinary column-analysis applicability.

Unmatched Records supports Source Only, Target Only and All Unmatched, with surplus groups and attributed contributors in keyless mode. Data Quality groups invalid keys, duplicate issues and conversion errors. Audit & Traceability brings together deduplication, rule-based matches, original-record traceability and execution details. Use context-aware controls, execution-scoped selection, stable paging and explicit full-execution, full-column and filtered populations. Show original values by default and offer prepared values and details where applicable. [R13](R13-detailed-mismatch-analysis.md) owns the investigation flow and [R18](R18-ui-ux-design.md) owns application-wide interaction and presentation standards.

The read projections and percentage presentation are delivered independently of the section navigation, table selection and shared interaction state. Detailed and filtered reports depend on [R14](R14-report-generation-and-export.md).


### Decision 67 — R14 export and reporting

The product owner approved the [R14 report specification](R14-report-generation-and-export.md). The decisions below govern implementation. Physical encodings and capacity are implementation validation topics. Earlier proposals for format eligibility, scope and report layout are superseded where this decision specifies behavior.

| Topic | Approved outcome |
| --- | --- |
| Placement | Dedicated Export & Reporting page and dashboard and applicable investigation shortcuts through one configuration and generation path. |
| Report types | Summary, Detailed, Discrepancy and Custom, with mode-specific evidence and mandatory provenance. |
| Scope | Complete Results for direct entry and Filtered Results by default from investigation. Resolve whole applicable sections before sorting and limits. Preview and disclose coverage. Preserve canonical metrics, verdict and execution status. |
| Format eligibility and Excel | Five formats. PDF is summary only, including eligible Custom reports. One Excel workbook with a dashboard Overview, selectable evaluated-record layout, safe typed cells and feasible row splitting. |
| CSV, JSON and ZIP | One CSV per selected applicable section, spreadsheet-safe by default. Strict versioned JSON. ZIP is packaging with a manifest and checksums. |
| PDF and HTML | Paginated management PDF with static charts and standalone interactive offline HTML with up to 100 detail entries per section and bounded nested detail. |
| Values and provenance | Original by default, Prepared or Both. Preserve rule evidence and standardized lineage. Retained stale and previous successful results use pinned evidence with a warning. |
| Generation | Editable presets, applicable controls, explicit generation, retry, settings freshness, repeat download and safe filenames. |
| Resources and security | Excel defaults to 10,000 detail entries per section, provisionally. CSV and JSON default to full detail, subject to admission. One active generation and one latest successful bundle per session, with atomic publication, owner-only access, invalidation and cleanup. |

### Decision 68 — Remaining release sequence

Complete R14, R15, R18, R16 and R17 in that order, followed by release readiness. R14 supplies functional export controls. R15 supplies reusable configuration persistence. R18 completes application-wide UX and branding before R16 capacity qualification and R17 comprehensive security verification. Release readiness covers integrated regression and deployment and release verification. [Implementation roadmap](../architecture/implementation-readiness.md#remaining-release-roadmap)
