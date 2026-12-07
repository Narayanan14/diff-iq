# R02 — Data Ingestion and Parsing

## Approval status

Approved. Implementation is Not Started. Verification is Not Tested.

## Objective

Convert supported inputs into a consistent internal dataset representation while preserving original ingested values and record traceability. Parse source and target independently.

## Scope

Excel worksheet and delimited file parsing, value preservation, lineage, and reparsing. [R01](R01-data-source-selection.md) defines input selection. R09 governs explicit type conversion.

## Functional requirements

- **R02-FR-001** — Excel parsing settings. Support worksheet selection, header presence and row position, footer rows to skip, and whether completely empty rows are ignored.
- **R02-FR-002** — Delimited parsing settings. Support automatic delimiter detection, manual delimiter selection, a custom delimiter, file encoding, header presence and row position, quote and escape characters, footer rows to skip, and whether completely empty rows are ignored.
- **R02-FR-003** — Delimiter review and override. Allow users to override a detected delimiter, inspect the parsed preview, and correct the configuration. Surface unreliable detection for review before treating the result as reliable.
- **R02-FR-004** — Quoted fields. Parse quoted delimiters, escaped quotes, and embedded line breaks according to the configured quote and escape rules.
- **R02-FR-005** — Independent parsing. Maintain independent source and target parsing configurations and parse each original input using its own settings.
- **R02-FR-006** — Generated names. Use `column_1`, `column_2`, `column_3`, and so on, based on each column’s original one-based position before unused columns are excluded. Apply this convention to headerless datasets and to populated columns with missing headers.
- **R02-FR-007** — Ambiguous names. Detect naming collisions and duplicate or ambiguous column names, including collisions between generated names and existing headers. Preserve valid existing names and surface unresolved conflicts for R05 schema comparison and R06 column mapping validation.
- **R02-FR-008** — Formula modes. Read cached Excel formula values by default and offer an optional formula-text mode. Communicate that cached formula results may be stale.
- **R02-FR-009** — Record traceability. Maintain stable internal record identifiers and original record references, record original row references and ingested row positions, and retain file and worksheet metadata where applicable.
- **R02-FR-010** — Reparsing. Reparse the affected original input when parsing settings change. Keep preview and profiling consistent with the active configuration. See [R03](R03-data-preview-and-profiling.md).

### Non-functional requirements

- **R02-NFR-001** — Header row usability. Use understandable and consistent user-facing header row numbering.
- **R02-NFR-002** — Resource and security validation. Apply R16 resource limits and R17 security limits during ingestion and surface violations.

## Configuration and defaults

| Setting | Excel default | Delimited default |
| --- | --- | --- |
| Worksheet | Automatic for one worksheet. Explicit selection for multiple worksheets under [R01](R01-data-source-selection.md) | Not applicable |
| Delimiter | Not applicable | Automatically detected |
| Encoding | Not applicable | UTF-8 |
| Header present | Yes | Yes |
| Header row when present | First row | First row |
| Quote character | Not applicable | Double quote (`"`) |
| Escape character | Not applicable | None |
| Footer rows to skip | 0 | 0 |
| Ignore completely empty rows | Yes | Yes |
| Formula mode | Cached values | Not applicable |

## Business rules

- **R02-BR-001** — Column boundaries and retention. Ignore unused columns outside the actual dataset boundaries and columns that have neither a valid header nor any data. Retain columns with valid headers even when all values are null or empty. Retain every populated column, including those without a header. Preserve valid existing headers when names collide.
- **R02-BR-002** — Original value fidelity. Preserve original ingested values as accurately as possible. Initially retain delimited values as strings wherever practical, preserve leading zeros in delimited values, and avoid uncontrolled type inference. Use R09 for explicit type conversion.
- **R02-BR-003** — Null and text distinctions. Where the format and parser permit, distinguish actual null values, empty strings, whitespace-only strings, and literal text. Never apply a blanket conversion of tokens such as `NULL`, `None`, `NaN`, `N/A`, `NA`, or `-` to null.
- **R02-BR-004** — Original data integrity. Keep the original uploaded file unchanged. Preserve original ingested values through subsequent profiling, normalization, deduplication, and comparison.
- **R02-BR-005** — Dependent state. When a parsed dataset changes, invalidate dependent profiling, schema validation, mapping validation, and reconciliation readiness as appropriate. Retain the latest successful session result as stale on input replacement or reparse, subject to R11 and R16. Its original references remain bound to the input versions used by that execution.
- **R02-BR-006** — Passive workbook ingestion. Never execute formulas, macros, or external data connections. Follow R17 for Excel ingestion.
- **R02-BR-007** — Lossless error handling. A malformed record blocks successful ingestion of the affected dataset. Reconciliation remains blocked until that dataset is successfully ingested. Skipping malformed records, truncating extra fields, padding missing fields, automatic record repair, and lossy decoding are prohibited.

  Structurally valid empty fields and correctly quoted fields containing delimiters or line breaks are valid when they comply with the configured parsing rules.

## Validation and error handling

Use clear, actionable errors or warnings as appropriate. Malformed records are blocking errors under R02-BR-007. Examples include unexpected additional fields, missing fields that violate the expected record structure, invalid or unclosed quotation marks, and other structural violations of the configured parsing rules. Error classification and recovery remain open for other cases where an approved policy is absent.

- **R02-FR-011** — Parsing validation. Handle unsupported or corrupt files, invalid worksheet selections, invalid header or footer row settings, unsupported encodings or decoding failures, invalid delimiter, quote, or escape settings, malformed or inconsistent delimited records, and datasets without usable structure or records. Apply the [approved empty-input policy](open-decisions.md#m-02-resolution). Reject completely blank delimited inputs and worksheets after configured parsing. Ingest structurally valid header-only inputs with their usable schema, zero records and a non-blocking warning. Preserve originals for retry. Both sides must ingest successfully before reconciliation. Surface ambiguous column names under R02-FR-007.
- **R02-FR-012** — Missing formula cache reporting. Block cached-value ingestion for any missing formula cache in the selected effective ingestion scope. Keep missing caches distinct from genuine nulls and legitimately empty calculated results. Identify the dataset, worksheet and cell. Preserve the original workbook and advise recalculating, saving and re-uploading it, or explicitly choosing formula-text mode when appropriate. Never switch automatically. Formula-text mode does not block solely for missing caches.
- **R02-FR-013** — Malformed record diagnostics and retry. Identify the affected dataset, the record or line reference where reliably identifiable, the expected structure, the actual structure, the error reason, and suggested corrective action. Omit exact counts and references that cannot be established reliably. Allow the user to correct the file or its parsing configuration and retry ingestion.

## Examples and edge cases

- A named column with only null values is retained. If an unused second column is omitted, a populated third column with no header still receives `column_3`.
- Under comma-delimited rules with three expected fields, `a,,c` contains a structurally valid empty field. A record with only two fields is malformed under the same rules.
- A delimited identifier such as `00123` retains its leading zeros. The text `NULL` can remain literal text.
- A quoted delimited field can contain the configured delimiter and a line break. Both remain part of a single field.

## Acceptance criteria

- **R02-AC-001** — Default Excel parsing. Ingest a selected worksheet with headers on its first row, valid data rows, and a completely empty row. Verify the first row supplies names, the empty row is ignored, and all populated data rows are retained with zero footer rows skipped. (R02-FR-001)
- **R02-AC-002** — Default CSV and TSV parsing. Ingest clean UTF-8 CSV and TSV fixtures with first-row headers, completely empty rows, and populated final rows using defaults. Verify automatic delimiter detection, correct column and value boundaries, exclusion of empty rows, and retention of the final data rows. (R02-FR-002, R02-FR-003)
- **R02-AC-003** — Delimiter review and override. Use ambiguous delimiter input and verify the uncertainty is surfaced. In separate trials choose a manual delimiter and supply a custom delimiter. Verify that the preview shows the expected columns and values after correction. (R02-FR-002, R02-FR-003)
- **R02-AC-004** — Independent parsing. Ingest inputs with different parsing configurations. Verify the columns and values for each against its configured settings, then change one configuration and compare the other dataset and settings with their prior state. (R02-FR-005)
- **R02-AC-005** — Header positioning and headerless data. Use a non-first header row in an Excel and a delimited fixture. Verify the configured user-facing row produces the expected names. For a headerless three-column dataset, verify that repeated ingestions use `column_1`, `column_2`, and `column_3` in original position order and retain the first data record. (R02-FR-001, R02-FR-002, R02-FR-006, R02-NFR-001)
- **R02-AC-006** — Footer and empty row controls. For Excel and delimited fixtures, configure footer exclusion and toggle the empty-row option. Verify the selected footer rows are excluded and the empty rows are included or excluded according to the setting. (R02-FR-001, R02-FR-002)
- **R02-AC-007** — Column retention and naming. Use a fixture with a valid `column_3` header over an all-null first column, an unused unnamed second column, and a populated unnamed third column. Verify the first column and its header are preserved, the second is omitted, and the name generated from the third position is `column_3`. Verify that the collision is surfaced for R05 and R06 validation without renaming the existing header. In a separate fixture with duplicate valid headers, verify that their names are preserved and the ambiguity is surfaced. (R02-FR-006, R02-FR-007, R02-BR-001)
- **R02-AC-008** — Delimited value fidelity. Ingest `00123`, whitespace-only text, an empty string, and literal null-like tokens. Verify the identifier retains its leading zeros, literal tokens retain their meaning, and distinctions among null, empty, whitespace-only, and literal values are retained where the parser and format represent them distinctly. (R02-BR-002, R02-BR-003)
- **R02-AC-009** — Quoted field parsing. Ingest records with a structurally valid empty field, a quoted delimiter, an escaped quote, and a correctly quoted multiline field using the applicable settings. Verify successful ingestion, the expected record and field boundaries, and preserved field contents. (R02-FR-002, R02-FR-004, R02-BR-007)
- **R02-AC-010** — Invalid input handling. Exercise invalid files, settings, byte sequences, and invalid dataset structure. Verify actionable diagnostics and no lossy decoding. Exercise blank-line-only delimited content and completely blank worksheets, including inputs made blank by configured settings. Verify failure, preserved originals and retry guidance. In both formats, ingest valid header-only data with zero records, preserved headers and a non-blocking warning. Exercise malformed headers separately. Separately submit a record with extra fields, a record with missing required fields, records with invalid or unclosed quotes, and another violation of the configured record structure. Within each trial, verify failed ingestion and blocked reconciliation, including when the other dataset is ready. Confirm that skipping, truncating, padding, or repair cannot produce a successful ingestion. (R02-FR-011, R02-BR-007)
- **R02-AC-011** — Formula modes. Given a workbook containing known cached results and formula text, verify default ingestion reads cached results and indicates possible staleness. Verify formula-text mode reads the formula text. Confirm no formula, macro, or external connection executes in either mode. (R02-FR-008, R02-BR-006)
- **R02-AC-012** — Missing cache. Use fixtures with missing caches, genuine blank cells, legitimately empty calculated results and available cached values. Verify only an in-scope missing cache triggers the missing-cache blocker in cached-value mode, with dataset, worksheet, cell and recovery guidance. Verify preserved originals, no automatic mode switch, and formula-text ingestion of a cacheless formula subject to other validation. (R02-FR-012)
- **R02-AC-013** — Original record lineage. With an input that has skipped rows, verify each ingested record has a stable ID, resolves to its original record and row reference, and has a distinct ingested position field. Verify file metadata and worksheet metadata where applicable. Check that downstream processing leaves the original values and file intact. (R02-FR-009, R02-BR-004)
- **R02-AC-014** — Configuration changes. Change a parsing setting on one side. Verify that side is reparsed from the uploaded file, its preview and profiling reflect the new configuration, and affected profiling, schema validation, mapping validation, and reconciliation readiness are invalidated. Verify the other input and its configuration remain intact. With sufficient resources, separately replace and reparse an input after a successful run. Verify the latest result is stale and its original values, locators, and input versions still resolve to the completed execution. (R02-FR-005, R02-FR-010, R02-BR-004, R02-BR-005)
- **R02-AC-015** — Limit violations. Use inputs that exceed applicable R16 or R17 limits and verify the violation is surfaced and the governing limit is enforced. (R02-NFR-002)
- **R02-AC-016** — Malformed record diagnostics and retry. Given a malformed record with a known location, verify that the error identifies the affected dataset and record or line reference, describes the expected and actual structures, explains the reason, and suggests a correction. Given an error that prevents reliable location or count detection, verify unknown exact references and counts are omitted. In separate trials, correct the file or the parsing configuration and retry. Verify successful ingestion with the correction and restored eligibility for reconciliation when the other prerequisites are met. (R02-FR-013, R02-BR-007)

## Dependencies

[R01](R01-data-source-selection.md), [R03](R03-data-preview-and-profiling.md), R05, R06, R09, R11, R15, R16, R17, and R18.

## Future enhancements

Configurable malformed-record exclusion and recovery with explicit user approval and an ingestion audit are deferred. See the [deferred capabilities](future-enhancements.md).

## Open technical decisions

- Excel native cell values versus formatted display values, including number formats that display leading zeros.
- Representation of physical line references for delimited records containing embedded line breaks.
- Verify reliable missing-cache detection against genuinely empty calculated values. An openpyxl `data_only` result of `None` is insufficient on its own.
- Classification and recovery for parsing errors other than malformed records, where product requirements leave them unspecified.

The [decision log](open-decisions.md#resolved-decisions) records the approved naming convention and malformed-record policy.
