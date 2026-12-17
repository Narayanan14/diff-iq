# Export & Reporting

Open **Export & Reporting** after a successful reconciliation, or use an export action in the dashboard or investigation. Each report uses the execution shown in **Execution Overview**. The execution status describes processing, and the acceptance verdict describes evaluation against the applied criteria. If inputs or settings have changed, or a later run failed, the retained execution can still be reported with its own inputs and effective configuration.

## Configure a report

| Preset | Includes | Formats |
| --- | --- | --- |
| Summary | Management overview, metrics, acceptance, schema, dataset and quality summaries | Excel, CSV, JSON, PDF, HTML |
| Detailed | Summary and applicable records or occurrence groups, differences, quality and audit evidence | Excel, CSV, JSON, HTML |
| Discrepancy | Summary and applicable mismatches, unmatched data, schema and quality discrepancies | Excel, CSV, JSON, HTML |
| Custom | Selected applicable sections with required execution details and lineage | Excel, CSV, JSON, HTML, or PDF with summary sections |

Changing the sections of a preset switches its report type to Custom. Switching formats retains the selected sections and shows a validation message if they are incompatible. Use the business column controls for report sections with projected records or contributors. Required keys, original references and rule evidence are included automatically. Choose Original, Prepared or Both where detail supports these representations. Prepared values reflect the saved execution's preparation, before comparison rounding.

## Choose the scope and preview coverage

Direct entry defaults to Complete Results. The dashboard summary opens the complete Summary report. The selected dashboard scope and detailed investigation shortcuts open the respective report sections with the originating scope. Column Analysis carries comparison columns and applicable difference bounds. Record Analysis carries outcomes, search and ordering. Unmatched Records carries the dataset side. Data Quality and Audit & Traceability open the relevant diagnostics, duplicate groups, rule matches, deduplication audit or original references. Keyless Group Analysis opens occurrence groups with contributors.

Use **Filtered Results** to inspect and edit filters by section. Scope uses the entire qualifying population and the selected sort. Investigation pagination has no effect. A column filter applies to its detail section. **Preview coverage** shows available, qualifying, included and omitted counts and applicable contributor coverage from the export service. Full-execution metrics and acceptance retain their original populations. Preview again after changing a report setting.

## Format preferences and limits

| Format | Preferences and limits |
| --- | --- |
| Excel | Record Summary, Side-by-Side Values or Both when Evaluated Records is selected. Optional charts in the overview. Default 10,000 entries per detail section, with a requested limit or explicit full detail. |
| CSV | Comma and UTF-8 with BOM by default. Set delimiter, encoding, ZIP packaging and detail limits. Spreadsheet-safe encoding is the default. Raw mode requires acknowledgement. Each section can be downloaded. Multi-file ZIPs include a manifest. |
| JSON | Pretty output by default with compact output available. Full detail or an explicit detail limit. |
| PDF | Summary sections, portrait or landscape, and applicable charts. The embedded font has limited glyph coverage. If a report cannot display a character, generate HTML or Excel. |
| HTML | Optional charts and 1–100 entries per applicable detail section, including bounded contributors. The default is 100. The file works offline. Search and sorting cover the included entries, and aggregate metrics describe the full execution. |

CSV encodes null as `\N`, empty text as an empty field and a literal initial backslash with a doubled backslash. See the writer guide for safe-mode escaping, precise values and format-specific encodings. [Format encodings](report-writer-formats.md)

## Generate and download

Click **Generate Report** after reviewing the preview. A successful generation replaces the previous report bundle. Change settings to prepare a new report. The existing files remain available with the settings and metadata used to produce them and an outdated warning, where applicable. A failed replacement can preserve the previous report. Downloads are repeatable while the bundle is retained. A new successful reconciliation, result eviction or session clearing revokes the associated artifact access.

A custom filename must use the chosen format's extension and pass the application's filename validation. Generated files can contain sensitive dataset values. Store and share them accordingly.

The current limits include 4 MiB per artifact and 16 MiB per bundle. The service also bounds planning, writer working memory and delivery overlap. A rejected request can be retried with fewer detail entries, fewer sections or a smaller compatible scope. The application does not reduce the request automatically. Deadline checks are cooperative. Capacity at the default Excel detail limit, large CSV and JSON exports, and HTML with wide strings is still being qualified, together with browser delivery peaks and hosted capacity. [Capacity observations and limits](report-writer-formats.md)

[Acceptance coverage](../requirements/traceability-matrix.md#r14-integrated-workflow-evidence) · [Export design](export-architecture.md)
