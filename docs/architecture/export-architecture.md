# Export architecture

Export orchestration reads a completed result through the result-query service. Format adapters consume authorized result projections, report settings and bounded resource access. They format the stored evidence without rerunning reconciliation, recomputing acceptance or changing metrics. The same contract applies to a retained stale result, using its own execution snapshot and original input versions. [R14](../requirements/R14-report-generation-and-export.md) · [Result query and consumption](result-and-metrics-design.md#result-query-and-consumption)

## Orchestration and adapter contract

1. Select the authoritative completed result by session and result ID. Atomically authorize it and acquire its dependencies. A superseded or evicted result cannot resolve through the current active datasets.
2. Validate report type and then scope, including complete results, full-filter results, discrepancy defaults and selected categories or columns.
3. Check mode applicability. Resolve the intended paired, occurrence, or summary relation and applicable units and metrics.
4. Require mandatory traceability for the requested detail. Protect those fields against selection changes.
5. Select format-specific security controls and validate the export request. Warn that output can contain sensitive data.
6. Estimate resource needs, including selected rows, cells, output size, format limits, session capacity and possible temporary files. Reject unsupported or unsafe requests with guidance.
7. Supply the immutable report request, result metadata and bounded read-only projection or batches to the selected exporter. Track meaningful progress where feasible.
8. Verify completeness, then publish the downloadable artifact. Keep report generation time, report scope and export settings separate from execution time and settings.
9. Clean up partial work on failure and return an export-specific diagnostic. Release temporary resources and result references when safe. Export failure leaves the completed result intact.

An exporter implements validation of format limits, safe encoding and artifact generation. It returns a complete artifact descriptor or an explicit failure. It receives only the requested appropriate data and mandatory provenance. Resource-aware generation can use bounded batches without promising specific limits or output sizes. [R14-FR-013–014](../requirements/R14-report-generation-and-export.md#functional-requirements) · [R16-FR-009](../requirements/R16-performance-and-scalability.md#functional-requirements) · [Session retention](session-and-state-management.md#latest-result-retention)

## Report types, scope and traceability

| Report type | Projection |
| --- | --- |
| Summary | Applicable execution overview, verdict and criteria, canonical metrics and distributions, schema, column, quality and deduplication summaries, and effective configuration summary. |
| Detailed reconciliation | Complete selected result detail, or an applicable filtered scope. Carry paired record/cell evidence or keyless groups and original contributors. Include original and normalized values, applicable differences and diagnostics. |
| Discrepancy | Applicable mismatches, unmatched records or occurrences, invalid keys, duplicate exclusions and unresolved groups, and conversion errors by default. Allow explicit inclusion of accepted-rule matches and intentional deduplication with distinct labels. |
| Custom | User-selected applicable categories, columns, value representation and record or cell scope where available. Required traceability stays in the output. |

Filter the complete relevant result before export. Pagination is a view concern and never bounds a filtered report. Preserve wide paired rows and long applicable cell outcomes or differences in the formats that support them. Keyless selected detail contains occurrence groups and participants, with no invented pairs, ordinary mismatches or cell statistics.

Every detailed record projection carries execution ID, record ID, side, original reference, original filename, applicable worksheet and reconciliation key, and primary outcome. Pair detail carries both originals and both dataset associations. Side-only detail carries the available original. Duplicate and occurrence analysis preserves group and contributor IDs. Cell detail adds column identity and applicable value, outcome and rule explanations, linking to the original records. Store shared metadata once where each entry has an unambiguous association. Include applicable source and target checksums and report metadata under R14. Numeric differences use the unrounded normalized basis and include rounded values separately for explanation where relevant. [R14-FR-003–006 and R14-BR-001–004](../requirements/R14-report-generation-and-export.md) · [R10 business rules](../requirements/R10-comparison-rules-and-tolerances.md#business-rules)

## Format adapters

| Format | Responsibilities and limits |
| --- | --- |
| Excel | Generate selected applicable worksheets for Summary, Configuration, Schema Comparison, Column Statistics, Record Results, Cell Differences, side-only, Matches With Rules, quality and deduplication audit. Use occurrence analysis in keyless results. Support wide and long detail, readable widths, frozen headers, filters and appropriate typed values. Preserve leading zeros and null/empty distinctions where applicable. Write untrusted text as data. Validate worksheet row and column limits and split where feasible. If complete safe output is unavailable, fail with an alternative and avoid silent truncation. |
| CSV | Offer single-category downloads and separate category downloads. Default to ZIP for combined multi-category exports with applicable summary, configuration, category files and manifest (execution, generation time, app version, scope and included files). Support applicable wide and long representations. Spreadsheet-safe escaping is default. Raw CSV requires explicit opt-in and a warning about spreadsheet formula execution. |
| PDF | Summary only. Present readable execution metadata, metrics, acceptance, distributions, schema, quality and applicable column summaries and configuration summary. Treat user content as safe text. |
| JSON | Provide valid structured metadata and selected detail with applicable wide or long representation and explicit nulls where required. Represent undefined metrics distinctly from defined numeric values and preserve mode applicability. Serialize values as data. Physical export schema and versioning remain technical design work. |
| Standalone HTML | Generate an offline summary or discrepancy-oriented report with trusted embedded assets, applicable charts, table search and sort, filters and expandable read-only investigation. Detailed generation is resource-limited and subject to safe completeness and browser capacity. Escape untrusted values, filenames, headers and config values in their output context. Require no external scripts, style resources, tracking or network requests. |

[R14-FR-007–012](../requirements/R14-report-generation-and-export.md#functional-requirements) · [R17-FR-006–007](../requirements/R17-security-and-data-privacy.md#functional-requirements)

## Mode, format and scope applicability

**S** means execution summary, **P** means applicable paired detail and cells, **O** means keyless occurrence and contributor detail. Discrepancy selections use the same applicable detail model with the R14 defaults. Custom scope selects applicable detail, and a filter applies to the full selected population in supported detail scopes. **Conditional** denotes HTML detail subject to practical limits and the format’s summary and discrepancy orientation. The table describes scope eligibility and the logical content returned, with exporter-specific fields to follow later.

| Format | Mode | Summary | Complete detail | Discrepancy | Custom or full-filter detail |
| --- | --- | --- | --- | --- | --- |
| Excel | Key-based | S | P | P | P |
| Excel | Row-position | S | P | P | P |
| Excel | Keyless | S | O | O | O |
| CSV | Key-based | S | P | P | P |
| CSV | Row-position | S | P | P | P |
| CSV | Keyless | S | O | O | O |
| PDF | Key-based | S | Outside scope | Outside scope | Outside scope |
| PDF | Row-position | S | Outside scope | Outside scope | Outside scope |
| PDF | Keyless | S | Outside scope | Outside scope | Outside scope |
| JSON | Key-based | S | P | P | P |
| JSON | Row-position | S | P | P | P |
| JSON | Keyless | S | O | O | O |
| HTML | Key-based | S | Conditional P | P | Conditional P |
| HTML | Row-position | S | Conditional P | P | Conditional P |
| HTML | Keyless | S | Conditional O | O | Conditional O |

Key-based output may include applicable key statistics, key references and key-based diagnoses. Row-position has applicable paired and cell statistics without reconciliation keys. Keyless uses side counts, matched occurrences, net surplus and coverage. Ordinary paired rates, ordinary mismatches and cell or column mismatch metrics are inapplicable. Include independent deduplication audit where relevant in any mode. HTML interactive filtering is limited to included results. An export initiated from filtered investigation binds the full selected server-side scope before generation. [R12 mode applicability](../requirements/R12-results-dashboard.md#business-rules) · [R14-BR-004](../requirements/R14-report-generation-and-export.md#business-rules)

## Undefined metrics and L-02

| Logical state | Example | Rendering and serialization |
| --- | --- | --- |
| DEFINED | 0% with positive denominator | Use the stored numeric value. |
| UNDEFINED | Overall rate after an empty comparison population | Human-readable rate displays `N/A`. Machine-readable output clearly distinguishes it from a number. |
| NOT_APPLICABLE | Paired rate in keyless comparison | Include the status for every in-scope mode-inapplicable metric, without a numeric value. |

Use the three approved logical states for every metric in the selected machine-readable report scope. For example, a real zero carries DEFINED and numeric zero, a zero-denominator rate carries UNDEFINED and no numeric value, and a paired rate in keyless mode carries NOT_APPLICABLE and no numeric value. A reason such as ZERO_DENOMINATOR can explain an undefined rate. Metrics outside the selected scope may be omitted. Preserve the matrix’s detailed-content restrictions. Validate equivalent encodings in tabular formats and manifests and verify human-readable `N/A` separately. No undefined or inapplicable metric becomes zero, 100%, or automatic criterion success.

L-02 is **approved and incorporated** as decision 23. Logical states and in-scope inclusion are fixed. JSON field names, status representation in tabular formats and other physical encodings remain subject to design and validation. M-01 still governs configurable acceptance behavior and column conversion-error denominators. [R11 metric formulas](../requirements/R11-reconciliation-engine.md#metric-formulas) · [R14-AC-009](../requirements/R14-report-generation-and-export.md#acceptance-criteria) · [Audit findings](README.md#deferred-audit-findings)

## Ingestion lineage and Excel error encoding

Preserve the authoritative detail scope and original reference fields from decision 37, including logical record and physical line span for delimited input and worksheet row/cell where applicable for Excel. For preserved Excel errors include original code and distinct EXCEL_CELL_ERROR reason as applicable. Preserve the source value kind and diagnostic distinction from text and null through safe export encoding, without changing eligibility, metrics or verdict. Physical report encodings remain subject to verification.
