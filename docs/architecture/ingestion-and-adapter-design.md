# Ingestion and adapter design

Dataset management coordinates independent source and target inspection, parsing, replacement, and profiles. Concrete Excel and delimited adapters implement an application-owned interface. Both supply the same [Dataset contract](data-model-and-contracts.md#dataset-and-lineage). The engine uses its values, column identities and original references independent of its format. Original format and file metadata remain available for lineage and reporting. [R01](../requirements/R01-data-source-selection.md) · [R02](../requirements/R02-data-ingestion-and-parsing.md) · [R03](../requirements/R03-data-preview-and-profiling.md)

## Adapter interface and flow

| Operation | Inputs | Success | Block or warning |
| --- | --- | --- | --- |
| Inspect | Session-owned uploaded resource, side and selected or detected format | Validated source format, original file metadata, Excel worksheet choices or delimited detection evidence | Content, format, archive, size and decoding issues as applicable. Surface unreliable delimiter detection for review. |
| Parse | Validated original resource, resolved per-side `DatasetConfig`, resource admission | One dataset version with original values, ordered schema, per-record references, dimensions and warnings | Invalid options, unusable input or malformed records return diagnostics. A blocked parse produces no runnable dataset for the new selection or settings. |

1. Validate the selected format against the actual content and permitted extensions. Validate upload size, filename safety, supported encoding where applicable and file integrity. Retain the original bytes unchanged within session resources and calculate SHA-256 for the selected file. Treat filenames as metadata and keep storage paths controlled by the application.
2. Discover format-specific settings. For Excel, list worksheet names and automatically select the sole worksheet, or require explicit selection when multiple worksheets exist. For delimited input, support automatic detection, a manual choice or a custom delimiter, with actionable feedback if detection is unreliable. Ingest one worksheet or delimited dataset per side. Cross-format pairing follows the same dataset boundary.
3. Apply approved header presence and position, footer skip count and completely empty row rules. Determine original column positions before removing unused columns. Preserve headers with all-null data and all populated columns. Drop unused columns outside the data boundary or those with neither a valid header nor data. Assign missing names as `column_<original one-based position>`. Retain duplicate or colliding labels and expose them for schema and mapping validation.
4. Build values, schema and lineage together. Assign stable record IDs within the ingested version and retain original locators, selected worksheet where applicable and separate ingested order. Keep original text, null and empty distinctions wherever the parser and format permit. Basic preview uses ingested originals.
5. Publish a successful new version on the affected side only. On input or parse changes, invalidate affected profiles, schema and mapping validation, deduplication preview, and readiness. Reparse that side from the original upload. Review and revalidate existing user mappings rather than silently replacing them. The other side stays intact. Retain the latest successful result as stale when inputs are replaced or reparsed, subject to capacity. Its original references stay bound to its own input versions. [Result ownership](result-and-metrics-design.md#result-provenance-and-retention)

[R01-FR-001–007](../requirements/R01-data-source-selection.md#functional-requirements) · [R02-FR-001–013 and R02-BR-001–005](../requirements/R02-data-ingestion-and-parsing.md)

## Format-specific responsibilities

| Adapter | Responsibilities |
| --- | --- |
| Excel | Use openpyxl behind the adapter for supported workbooks. Discover and validate worksheet selection before parsing. Read cached formula values by default and warn that they may be stale. In explicit formula-text mode, preserve formula text as inert data. Report missing caches separately from ordinary null values and retain cell or record context where reliable. Prevent formulas, macros, objects, scripts and external workbook links or connections from running or being followed. Accept only supported workbook content. |
| Delimited | Use the standard library and Polars where each satisfies the approved parser semantics. Apply encoding, delimiter, quote and escape settings and handle quoted delimiters and embedded line breaks as part of logical records. Use string input representations wherever practical and preserve leading zeros in delimited values. Keep inference separate from parsed values. Avoid blanket conversion of literal null-like strings. Keep known original record or line references separate from ingested position. |

Malformed or inconsistent delimited records block the ingestion and therefore reconciliation readiness under the approved policy. Report side, expected and actual structure where reliable, locator, reason and a correction or retry path. Preserve an original upload for permitted reparse within its session. Exclusion or partial-recovery modes remain deferred. [R02 validation and error handling](../requirements/R02-data-ingestion-and-parsing.md#validation-and-error-handling) · [R17-BR-003](../requirements/R17-security-and-data-privacy.md#business-rules)

## Inferred type ownership

M-07 is addressed at the architecture boundary. **Core schema analysis owns inferred semantic type information** for an ingested dataset version and column identity. Validation orchestration requests the necessary schema evidence directly from this headless operation before any gate that consumes it. Schema comparison and optional detailed profiling read evidence from the same owner. If detailed profiling starts first, it can request that operation too. Actual evidence and error states are bound to the specific ingested version, and reparsing invalidates affected evidence. This is a logical ownership choice with the physical inference algorithm and reuse mechanics still open.

| Information | Producer and consumer | Meaning |
| --- | --- | --- |
| Ingestion metadata | Adapter, then dataset management | Observed column label, position, representation, and source metadata. A parser storage type is evidence about representation. |
| Required inferred type | Core schema analysis, called by application validation or profiling | Read-only semantic evidence used for applicable schema reporting and checks even when no detailed profile exists. Inferred differences alone are informational. |
| Detailed profile | Headless profiling, requested per side through dataset management | Full-population statistics and samples under R03. Reads schema-owned inferred types. Its failure leaves originals intact. Schema validation uses its own evidence. |
| Configured conversion type | Active rules resolved into the execution snapshot | Explicit user instruction for working values. Required Strict compatibility conversions must succeed during preparation to resolve applicable incompatibilities. |

An unavailable required check remains visible as pending until evaluated, or blocking if the prerequisite has definitively failed under the relevant gate. Optional profile completion never serves as validation evidence. Leave exact inference, null and distinct statistics, duplicate counting and sample semantics to the existing open design work. [R03-FR-003–006](../requirements/R03-data-preview-and-profiling.md#functional-requirements) · [R05-BR-001–002](../requirements/R05-schema-comparison.md#business-rules) · [R11 validation gates](../requirements/R11-reconciliation-engine.md#preliminary-and-data-dependent-gates)

## Profiling, errors and resource boundaries

- **Basic profile.** Derive filename, format, size, worksheet, counts and column labels from the published metadata. Slice ingested originals in original order, defaulting to 100 rows or all available if fewer. Changing preview size affects presentation only.
- **Detailed profile.** Run applicable type, null, distinct, extrema, length, sample, and exact duplicate statistics on demand for each full active dataset. Use columnar aggregation and staged materialization to keep temporary work bounded. Keep type-dependent and unavailable statistics distinguishable from numeric zero.
- **Diagnostic contract.** Return severity and code, input side, stage, optional reliable row/column or option context, a sanitized message and actionable recovery guidance. Keep nonblocking warnings separate from blocked dataset publication. Secure internal logs and preserve sensitive values only in authorized session evidence where required for investigation.
- **Resource and security boundaries.** Application admission checks upload size, dimensions, workload and concurrency at applicable stages. Adapters enforce applicable format checks, archive compressed-entry and expanded-size limits before unsafe expansion, parsing limits and decoding integrity. Reject unsupported executable, macro-enabled and password-protected types. Keep temporary uploads and sensitive data within the owning session and release unused resources under R16/R17. Deployment limits remain subject to validation.

[R03 business rules](../requirements/R03-data-preview-and-profiling.md#business-rules) · [R16 resource rules](../requirements/R16-performance-and-scalability.md) · [R17 upload and diagnostics](../requirements/R17-security-and-data-privacy.md#functional-requirements)

## Deferred ingestion decisions

M-02 remains due before ingestion implementation. Define zero-record and header-only input treatment, reliable formula-cache detection, and downstream treatment of missing caches. A cache-missing indicator is separate from ordinary null representation even while downstream eligibility and conversion behavior remain open.

Excel native versus formatted display values, including displayed leading zeros, require a fidelity decision and representative workbook fixtures. The approved delimited leading-zero behavior still applies. Physical multiline row references and parser behavior outside specified malformed-record handling remain open. Validate library paths against quoting, escaping, line endings, encodings, ambiguous headers, worksheet selection, missing caches, and resource behavior before selecting a parser implementation. [R02 open technical decisions](../requirements/R02-data-ingestion-and-parsing.md#open-technical-decisions) · [Audit findings](README.md#deferred-audit-findings)
