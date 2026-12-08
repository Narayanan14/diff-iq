# R01 — Data Source Selection

## Approval status

Approved. Streamlit selection and preparation are implemented with selection and ingestion evidence. Full acceptance remains pending for execution and retained-result integration. See the [traceability matrix](traceability-matrix.md#r01-selection-evidence).

## Objective

Enable users to select source and target datasets independently for one-to-one reconciliation across supported file formats.

## Scope

Dataset selection and replacement for one reconciliation execution. [R02](R02-data-ingestion-and-parsing.md) defines how the selected inputs are parsed.

## Functional requirements

- **R01-FR-001** — Dataset selection. Support one source dataset and one target dataset per execution.
- **R01-FR-002** — Supported formats. Accept Excel workbooks (`.xlsx`) and generic delimited text, including CSV, TSV, pipe-delimited, and custom-delimited files. Accept .csv, .tsv, .txt, .psv, .dat and .tab case-insensitively. Validate content independently of the extension. The extension does not determine the effective delimiter. Content validation must allow candidates in the approved R02 encodings, including supported BOM-less UTF-16 and UTF-32, while continuing to reject unsupported binary files. Final encoding resolution and strict decoding belong to R02. Decision 40 rejects decoded NUL during strict parsing. Expected zero bytes in a plausible wide encoding are not sufficient evidence of binary content.
- **R01-FR-003** — Format pairing. Support both same-format and cross-format dataset pairings.
- **R01-FR-004** — Independent configuration. Allow independent source and target ingestion configurations, including delimiter settings for delimited files.
- **R01-FR-005** — Worksheet listing. Retrieve and display eligible worksheet names in workbook order. Include visible, hidden and very hidden worksheets and label the hidden states. Exclude chart sheets and other non-worksheet objects. Keep the original worksheet identity separate from the display label. Preserve the workbook and its visibility settings.
- **R01-FR-006** — Worksheet selection. Select exactly one worksheet per uploaded workbook. Automatically select a sole eligible worksheet. Require explicit user selection when multiple eligible worksheets exist, regardless of visibility. Report when no selectable worksheet is available. Apply these rules independently to source and target.
- **R01-FR-007** — Dataset replacement. Allow the user to replace either dataset before execution.

### Non-functional requirements

- **R01-NFR-001** — Input limits. Apply file size, resource, and security validations defined by R16 and R17.

## Configuration and defaults

Each execution uses one source dataset and one target dataset. Each Excel workbook contributes one selected worksheet under R01-FR-006. Source and target settings are independent. [R02](R02-data-ingestion-and-parsing.md#configuration-and-defaults) defines parsing defaults. Delimited drafts default to automatic detection and support explicit common and custom choices. R02 resolves detection, decoding and record parsing.

## Business rules

- **R01-BR-001** — Explicit execution. File selection does not automatically start reconciliation. Upload performs selection and applicable validation only. R02 requires explicit Ingest Data or Apply & Re-ingest commands.
- **R01-BR-002** — Replacement state. Replacing either dataset invalidates dependent configurations and results as appropriate. User-configured comparison rules remain intact unless the user changes them.
- **R01-BR-003** — Execution prerequisites. Reconciliation requires both datasets to have been successfully selected and ingested.

## Validation and error handling

Validation occurs for the affected input. The execution prerequisites still apply when an input fails validation.

- **R01-FR-008** — Unsupported format. Reject unsupported file formats with an actionable error.
- **R01-FR-009** — Invalid input. Reject invalid, corrupt, or inaccessible files as datasets. Prevent ingestion when the selected worksheet is invalid or unavailable.

## Examples and edge cases

- Excel versus Excel, including different worksheets from separate workbooks.
- CSV versus CSV, TSV versus TSV, and CSV versus TSV.
- Excel versus CSV or another supported delimited format.
- Delimited inputs configured with different delimiters.

## Imported worksheet and format expectations

R15 applies [Decisions 46–48](open-decisions.md#m-03-resolution) when a reusable configuration supplies an expectation. An unresolved expectation requires explicit resolution. A sole differently named worksheet cannot satisfy a missing expected binding implicitly.

## Acceptance criteria

- **R01-AC-001** — Excel preparation. Upload a single-worksheet workbook and a multi-worksheet workbook, then repeat with source and target reversed. Verify that each worksheet list appears, the sole worksheet is selected automatically, and the multi-worksheet dataset stays unprepared until the user selects one worksheet. Verify that changing the explicit selection leaves the other workbook’s selection intact and that both datasets can be prepared with one worksheet each. Exercise visible, hidden and very hidden worksheets, original names and order, chart sheet exclusion, and the no-eligible-worksheet message. (R01-FR-001, R01-FR-002, R01-FR-005, R01-FR-006)
- **R01-AC-002** — Delimited preparation. Given a CSV source and a TSV target, prepare both datasets with their respective delimiter settings. Changing one setting leaves the other intact. Repeat with two inputs of the same supported delimited format. Check all six supported, case-insensitive extensions and verify the extension alone does not set the delimiter. Verify representative non-ASCII BOM-less UTF-16 LE/BE and UTF-32 LE/BE can reach R02 for an explicit encoding choice. Verify the selection gate still rejects unsupported binary content. (R01-FR-001, R01-FR-002, R01-FR-003, R01-FR-004)
- **R01-AC-003** — Cross-format preparation. Given a valid Excel source and delimited target, prepare the selected worksheet and the parsed delimited dataset for the same execution. Repeat with the formats reversed. (R01-FR-002, R01-FR-003)
- **R01-AC-004** — Invalid and unsupported inputs. Submit an unsupported file, a corrupt workbook, an inaccessible input, and an invalid worksheet selection in separate cases. Verify that each fails to become a usable dataset and that the unsupported file produces an actionable error. (R01-FR-008, R01-FR-009)
- **R01-AC-005** — Execution gating. With only the source ready, only the target ready, or either input failing ingestion, verify that reconciliation cannot run. After both inputs are valid, verify that choosing the files alone has started no execution. (R01-BR-001, R01-BR-003)
- **R01-AC-006** — Replacement. With comparison rules, dependent configuration, and prior results in place, replace each dataset in separate trials. Verify that dependencies on the prior dataset are invalidated, prior results no longer apply to the current inputs, and the comparison rules retain their configured values. (R01-FR-007, R01-BR-002)
- **R01-AC-007** — Input-limit enforcement. Use inputs that violate applicable R16 and R17 validation rules and verify that the file selection flow enforces the required outcomes. (R01-NFR-001)

## Dependencies

[R02](R02-data-ingestion-and-parsing.md), R15, R16, R17, and R18.

## Future enhancements

Database connectors, SQL query-based sources, multiple source or target datasets, multi-file reconciliation, and multi-sheet reconciliation within one execution are deferred. See [future enhancements](future-enhancements.md).

## Open technical decisions

The [decision log](open-decisions.md#resolved-decisions) records the approved extension and worksheet selection behaviour in decisions 1, 24 and 25.
