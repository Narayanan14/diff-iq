# R03 — Data Preview and Profiling

## Approval status

Approved. Implementation is Implemented. Verification is Not Tested at the requirement level. See [criterion evidence](traceability-matrix.md#r03-preview-and-profiling-evidence).

## Objective

Allow users to inspect and understand the source and target datasets before configuring reconciliation. Provide automatic basic profiling and user-initiated detailed profiling.

## Scope

Preview and profiling of each successfully ingested dataset under its active [R02 parsing configuration](R02-data-ingestion-and-parsing.md).

## Functional requirements

- **R03-FR-001** — Automatic basic profiling. After successful ingestion, automatically show the original filename, file format, file size, selected worksheet where applicable, ingested record and column counts, column names, and a dataset preview. Provide this independently for source and target.
- **R03-FR-002** — Configurable preview. Show a configurable number of ingested records with their parsed column names and values so users can check the parsing result. If the dataset has fewer records than the configured preview size, display all available records.
- **R03-FR-003** — On-demand detailed profiling. Allow users to initiate detailed profiling independently for either dataset.
- **R03-FR-004** — Detailed statistics. Where applicable, show column-level inferred data type, null count and percentage, distinct value count and percentage, minimum and maximum values, minimum and maximum string lengths, and representative sample values. Show the exact duplicate record count at dataset level. Report preserved Excel errors separately from genuine null counts and retain original values and locations.
- **R03-FR-005** — Statistics presentation. Clearly distinguish dataset-level and column-level statistics. Display type-dependent statistics only where meaningful. Distinguish unavailable or inapplicable statistics from numeric zero.

### Non-functional requirements

- **R03-NFR-001** — Resource-aware profiling. Detailed profiling must be resource-aware and comply with the configured limits under R16.

## Configuration and defaults

The default dataset preview size is 100 records. Users can configure the preview size for inspection and request detailed profiling for either dataset. The application sets a configurable engineering ceiling of 500 preview rows and also bounds the preview payload. If its byte budget limits the displayed prefix, the preview explains the reduced count. Deployment tuning remains subject to resource and UI validation.

## Business rules

- **R03-BR-001** — Preview order. Preserve the ingested record order in the default preview.
- **R03-BR-002** — Preview and execution independence. Preview size affects only the number of displayed records. Changing it leaves the dataset, profiling statistics, and reconciliation scope unchanged and does not trigger unnecessary reparsing or reconciliation.
- **R03-BR-003** — Statistics population. Calculate full-dataset statistics using the active ingested dataset and its parsing configuration, including records outside the preview.
- **R03-BR-004** — Original record integrity. Preview and profiling preserve record counts, record order, and original values. Preview leaves records unnormalized and retains duplicates. Detailed profiling does not convert original values.
- **R03-BR-005** — Informational type inference. Treat inferred types as informational. They do not automatically become mandatory comparison types. Report inference evidence as unavailable where values are insufficient, including for header-only datasets. Preserve the schema and actual zero record count.
- **R03-BR-006** — Profiling invalidation. Invalidate affected profiling results when changed parsing settings are applied or the active input is invalidated. Unapplied drafts leave published profiles for the current version intact.

**Approved statistics semantics.** Count genuine parsed nulls and typed Excel errors separately. Their percentages use all ingested records. Distinct counts and percentages exclude nulls and typed Excel errors and use kind-aware original-value equality. Numeric equivalents share one value, while numeric text is distinct. Strings compare case-sensitively without normalization. Count excess duplicate occurrences over all ingested columns, excluding rows with typed Excel errors and reporting their record count separately. Nulls compare equal, including in retained physically blank and explicit all-null rows with equal ingested values. Formatting and lineage remain available in the originals and do not affect the counts. A zero denominator is N/A. Header-only inputs have zero counts and unavailable inference. See [Decisions 42–45](open-decisions.md#r03-product-decision-resolution).

## Validation and error handling

An ingested dataset is required for profiling. Represent inapplicable statistics distinctly as specified in R03-FR-005.

- **R03-FR-006** — Profiling prerequisites and failure. Require successful ingestion before profiling. Report profiling failures clearly. A detailed profiling failure preserves the underlying dataset.

## Examples and edge cases

- A preview that displays five rows from a larger dataset leaves the full dataset available for reconciliation and statistics.
- For a column that cannot reliably be read as numeric, represent numeric minimum and maximum as inapplicable and show any meaningful string-length statistics.

## Acceptance criteria

- **R03-AC-001** — Automatic basic profiles. Ingest a source worksheet and a delimited target with known dimensions. Verify that each automatically shows its expected filename, format, size, worksheet when applicable, ingested counts, column names, and preview. (R03-FR-001)
- **R03-AC-002** — Independent previews. Load two datasets with known row order and distinct columns, one with more than 100 records and one with fewer. Verify that the first default preview displays 100 records and the second displays all available records, each with its own parsed names and values in ingested order. Change the preview size and verify the displayed count follows the setting up to the number of available records. (R03-FR-001, R03-FR-002, R03-BR-001)
- **R03-AC-003** — Preview effect on processing. For a dataset larger than its preview, capture the profiling statistics and change the preview size. Verify the statistics, dataset, and original records remain intact. Verify that changing only the display count starts neither a reparse nor a reconciliation. Explicitly run reconciliation and verify the full dataset remains in scope, including records outside the preview. (R03-FR-002, R03-BR-002, R03-BR-003, R03-BR-004)
- **R03-AC-004** — On-demand profiling. After both datasets are ingested, verify basic profiles appear automatically. Request detailed profiling on only one side and verify that detailed profiling runs for that side alone. (R03-FR-001, R03-FR-003)
- **R03-AC-005** — Null, distinct, and sample statistics. Use a dataset larger than its preview with known null and distinct values and defined expected results under the approved technical semantics. Verify each column’s counts and percentages against the full dataset and verify sample values are drawn from the corresponding column. (R03-FR-004, R03-FR-005, R03-BR-003)
- **R03-AC-006** — Exact duplicate statistics. Use a dataset with known exact duplicates, including duplicates outside the preview. Verify the dataset-level count against expected results under the approved duplicate-count definition. (R03-FR-004, R03-FR-005, R03-BR-003)
- **R03-AC-007** — Type-appropriate statistics. Profile a reliably numeric column and a text column of known string lengths. Verify expected numeric bounds and string-length bounds where meaningful. Confirm unavailable or inapplicable values are distinguishable from a genuine numeric zero. (R03-FR-004, R03-FR-005)
- **R03-AC-008** — Informational inference and preservation. Profile a column with inferable values and an existing comparison type configuration. Include a header-only input with preserved columns, zero rows and unavailable type evidence. Verify the inferred type is displayed for the populated fixture while comparison type configuration, record counts, record order, and original values remain intact. Profile a typed Excel error, its literal string lookalike and a genuine null. Verify separate counts and unchanged originals. (R03-FR-004, R03-BR-004, R03-BR-005)
- **R03-AC-009** — Parsing changes. Change one input’s parsing so that its ingested columns or records change. Verify that the old affected profiling results are invalidated and current preview and profiling results reflect the new parsing configuration. Verify a draft edit leaves the current profile intact before applying the change. (R03-BR-003, R03-BR-006)
- **R03-AC-010** — Failure handling. Attempt profiling before successful ingestion, then induce a detailed profiling failure after successful ingestion. Verify the prerequisite is enforced, the failure is reported clearly, and the ingested dataset remains intact. (R03-FR-006, R03-BR-004)
- **R03-AC-011** — Profiling resource limits. Run detailed profiling with data that would exceed a configured R16 resource limit. Verify the operation respects the limit and preserves the dataset. (R03-NFR-001, R03-FR-006)

## Dependencies

[R01](R01-data-source-selection.md), [R02](R02-data-ingestion-and-parsing.md), R05, R07, R08, R09, R15, R16, R17, and R18.

## Future enhancements

See the product-level [deferred capabilities](future-enhancements.md).

## Technical follow-through

The application uses conservative informational inference. Delimited numeric and Boolean inference requires consistent recognizable evidence from non-null strings. Excel uses original native kinds and reports mixed evidence. This operation is callable independently of optional detailed profiling. Preview payload and exact profile work limits remain deployment-tunable. Full reconciliation and comparison-type acceptance depend on their owning requirements.
