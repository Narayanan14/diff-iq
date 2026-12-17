# Report writer formats and encodings

The application composes all five writers into each session's export service. They consume the common preview, effective query and pinned projections. An export package and its individual artifacts share one generation ID. The common service checks writer counts against the preview, validates the candidate before publication and authorizes subsequent retrieval against the owning session. [Export architecture](export-architecture.md) · [R14](../requirements/R14-report-generation-and-export.md)

All formats distinguish execution time from export time, and preserve the execution ID, immutable input associations, stored verdict and authoritative result status. Summary and Detailed include the applied configuration. Details carry requested value representations, mandatory original references and business keys when applicable. A retained error pair has its own cell section in Detailed, including the other evaluated cells. Custom can select Evaluated Cells and choose specific outcomes and comparison mappings with its section query. Keyless uses occurrence groups, with distinct group and contributor coverage. A limited report contains the deterministic prefix of the selected scope.

## Excel workbook

The workbook opens to an Overview with input dimensions, status and verdict, selected result statistics and coverage. The optional native chart uses stored outcome counts, including cached data for compatible readers. Applicable selected sections get their own sheets. Empty selected detail sheets retain their headers and zero coverage. Execution Details includes pinned execution metadata and generation identity. Export Coverage includes available, filtered, selected and excluded counts, limits, the effective section query and individual sheet row counts.

Evaluated Records defaults to Record Summary. Side-by-Side Values shows the mapped source and target fields selected for export. Both combines the layouts in one row per pair. Business keys and outcomes precede traceability. Mismatched Cells and the other long cell sheets show source and target values, one stored outcome, exact differences, rounded and tolerance evidence, and both original record and cell references. An explicit rank is used for composite-key components and physical column positions disambiguate repeated labels.

XlsxWriter 3.3.6 uses sequential constant-memory rows with ordinary filters, freeze panes and reusable styles. Temporary XML is written to a private per-generation directory that is removed at the end of the operation. The worksheet row budget accounts for the repeated header and splits sequentially into numbered sheets. Width above 16,384 columns and text above 32,767 UTF-16 code units are rejected. The writer also checks library return codes and validates the closed workbook's sheet layout, row counts and absence of external relationships, executable hyperlinks and worksheet formulas. Native chart references come from the application.

Data text is always written explicitly as text. Null is the literal marker `\N` and empty text is `\E`. A literal leading backslash in input text is doubled. Physically absent layout fields may be blank. Exact identifiers and decimals or fractions outside Excel's 15-significant-digit representation use text. Supported integer, Boolean and exact numeric values can use native cells. Timestamps and time-zone-bearing values use ISO text or typed evidence carrying the stored lexical value and exact domain. Typed Excel errors use a tagged text representation so the workbook reader can distinguish an error from literal text without executing a formula. Excel readers that coerce text to numbers, or fail to reverse the markers, can lose these distinctions.

Percentages use adaptive formatting and exact evidence accompanies applicable rates. Undefined or inapplicable values render as `N/A` with a distinct status and explanation.

## CSV section files and ZIP

A section CSV uses a header and an initial metadata row. The `Row Kind` column identifies the metadata, aggregate, detail and contributor rows. Each physical data row carries the execution ID. The metadata row identifies generation, pinned datasets, effective scope, coverage and encoding. Every detail row carries its original record associations. Contributor rows link to a report group ID. Empty sections retain metadata and headers.

The default dialect is comma, UTF-8 with BOM, double quoting and CRLF. Tab, pipe, semicolon and printable single-character custom delimiters other than the quote and space are supported. UTF-8, UTF-8 with BOM, UTF-16 with BOM and Windows-1252 use strict encoders. An incompatible encoding or delimiter is rejected. The local read-back validator bounds individual fields to the standard CSV reader's field size limit.

After decoder-level CSV quoting, `\N` is null, an empty field is empty text and a doubled initial backslash decodes to a literal backslash. Whitespace-only text keeps its original content after decoding. In Safe mode an apostrophe prefixes formula-triggering text (including after leading whitespace or controls) and any leading apostrophe is doubled. The decoder reverses this prefix after handling null and backslash escaping. Headers use the same protection. Typed negative numbers remain numeric text without formula escaping. Raw mode requires explicit acknowledgement and removes the spreadsheet-specific apostrophe convention. Raw retains the CSV dialect, null encoding, coverage and provenance safeguards. Spreadsheet and ETL readers vary in their handling of markers, apostrophes, leading zeros, large numbers and whitespace. Read through the documented decoder for faithful text recovery.

Multi-section CSV defaults to one ZIP artifact alongside the individual CSVs. A single section is delivered as CSV. `manifest.json` schema version 1 contains the generation ID and timestamp, execution and export settings, effective per-section queries, coverage, serialization settings, and file metadata. Each file entry gives its section, exact byte length, SHA-256 and logical entry and contributor counts. Its `record_count` counts physical report rows after the header and metadata row. Aggregate logical entries can expand to multiple physical rows. The manifest is excluded from the checksum table. Validation checks the exact generated entry names and sequence, reads the enclosed CSV members, and verifies each member length and digest against the individually staged file and manifest before publishing.

## JSON schema version 1

JSON uses UTF-8 and defaults to a readable layout with indented sections and one detail object per line. Compact mode removes layout whitespace. The top-level keys are `schema_version`, `report` (generation ID and time), `execution` (pinned reporting metadata and settings), `coverage`, `serialization` and `sections`. Sections are keyed by stable section ID. Each selected applicable section has an `entries` array and group sections add a `contributors` array. Group entries include their contributor coverage. Composite keys are ordered arrays of column bindings and projected values. References and cell locations are objects. Selected value representations are identified by the execution settings and operand states identify conversion failures and normalized nulls.

Null, empty strings, Booleans and ordinary identifiers are native JSON values. Values beyond the safe integer range and exact decimals are objects such as `{"$type":"integer","value":"9007199254740993"}` and `{"$type":"decimal","value":"10.000000000000001"}`. Exact rational values use `{"$type":"rational","value":["1","3"]}` with numerator first. Temporal tags carry ISO 8601 or the preserved source representation when the original has no valid ISO equivalent. Prepared temporal values also carry their exact semantic domain and operand. Typed Excel errors use the `excel_error` tag and retain their raw code and distinct diagnostic reason.

Metric objects use `status`. `DEFINED` carries a numeric count or percentage, plus exact rational evidence for a rate and applicable numerator and denominator. `UNDEFINED` and `NOT_APPLICABLE` carry a reason without a value. The strict serializer rejects non-finite numbers, and read-back checks UTF-8, unique object keys, finite values, metadata, selected sections and row counts.

## Resource behavior

CSV writes rows and ZIP copies member data incrementally to the metered sink. JSON emits one entry at a time and validates a bounded UTF-8 document one entry at a time. Excel uses bounded scratch and streams compressed output. Application safeguards remain 4 MiB per artifact and 16 MiB per bundle, with separate working, projection and simultaneous-retention budgets. These caps include the separate CSVs and their ZIP. The service returns an actionable resource or format error if the request cannot fit. Limits apply to the requested output and there is no implicit reduction of detail.

The current Streamlit delivery path still needs per-file base64 and browser decoding copies. Writer disk and memory use, actual artifact size and delivery capacity are separate constraints. Generation deadlines remain cooperative. Browser-level access revocation after production replacement or eviction, hosted expiry and concurrent capacity remain verification conditions.

[Writer read-back tests](../../tests/integration/test_report_writers.py) · [Report settings](../../src/diffiq/services/export_settings.py) · [Generation service](../../src/diffiq/services/export_service.py)


## Local writer measurements

A synthetic keyed Detailed report was generated on Windows 11 with 12 logical processors, Python 3.12.6, Polars 1.44.2 and XlsxWriter 3.3.6. Inputs had four columns including a composite ID and region, Decimal-normalized amounts with 18 fractional digits and variable-width notes. Target IDs were changed every 97 rows and amounts every 13 rows. A missing region every 503 rows exposed invalid-key paths. Each input size was tested once per format and scope. Timings include the session service path and can vary under other local activity.

| Records per side | Default Excel, Original | Full CSV and ZIP, Original | Full JSON, Original | 100-entry Excel, Both | 100-entry CSV + ZIP, Both | 100-entry JSON, Both |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 477,131 B · 2.64 s | 1,911,306 B · 2.70 s | Per-file cap | 129,119 B · 0.63 s | 613,537 B · 0.20 s | 2,341,436 B · 0.27 s |
| 10,000 | Working budget | Per-file cap | Per-file cap | 170,634 B · 0.76 s | 806,273 B · 0.37 s | 3,509,789 B · 0.68 s |
| 25,000 | Working budget | Per-file cap | Per-file cap | 178,676 B · 0.84 s | 848,195 B · 0.36 s | 3,746,763 B · 0.50 s |

The 1,000-row Full CSV test produced 19 CSVs and a 139,554-byte ZIP. The archive was 92.2% smaller than its uncompressed members including the manifest. The retained bundle holds both copies. The default 10,000-entry Detailed Excel request was rejected by the workbook XML working reservation before a final workbook was staged. Full CSV at 10,000 and 25,000 rows exceeded 4 MiB on `evaluated_records.csv` before ZIP packaging. Full JSON hit the per-file cap even at 1,000 rows.

The measured caps are restrictive for ordinary Detailed scenarios. Streaming scratch reduces writer RAM and helps workbook generation, while the delivery path still needs one whole file and its encoded copies. A future capacity decision should measure scratch, retained bundles and browser delivery independently. Peak memory, hosted capacity and concurrent delivery were outside these measurements.

## PDF and standalone HTML

Both adapters stage one artifact through the common service. Execution and acceptance remain separate in the report header. Aggregate metrics describe the retained execution. Scope, section counts, and any limits describe the report. A stale or previous-success warning is part of the exported execution context. Both formats warn that the file may contain sensitive dataset data.

### Management PDF

PDF accepts Summary and Custom reports made up of applicable summary sections. ReportLab 4.5.1 renders A4 portrait by default. The existing landscape option can accommodate wider summaries, and the chart preference controls the static record-outcome chart. On the first page the reader sees the verdict, execution status, comparison and schema modes, and applicable KPIs. Subsequent pages repeat headers and carry numbered footers. Tables wrap long names and paginate without capping selected summary data. Column statistics retain mapped names, identities, counts, outcomes and rates. Acceptance shows the stored criterion, expected and actual values, result and reason.

Paragraphs escape untrusted text before ReportLab processes formatting. Vector bars use stored outcome counts and omit empty distributions. Bitstream Vera fonts ship with ReportLab and are embedded as subsets. Unsupported glyphs produce a format error with guidance to export HTML. PDF uses no system-font lookup, PDF actions, attachment objects or executable hyperlinks. pypdf 6.21.4 reopens the staged report and checks page dimensions, numbering, metadata, applicable headings, the overall match rate and disallowed catalog or page features.

### Offline HTML

HTML supports Summary, Detailed, Discrepancy and Custom. Jinja2 packages a stylesheet, browser script and inert UTF-8 JSON block in one file. The data uses the exact tags and metric-state semantics of the [JSON schema](#json-schema-version-1). JavaScript compares tagged numbers using exact integer or rational arithmetic and uses temporal order for supported typed timestamps and prepared temporal evidence. Dates, precise numbers, empty text, nulls, Excel errors and conversion outcomes remain distinct. Technical details keep the original tags, row references, rule evidence and version associations accessible.

The responsive sidebar links to selected applicable sections. Charts use browser-native meters with exact counts or rate evidence on hover and focus. The installed full Plotly bundle alone occupies 4,851,164 bytes, beyond the 4 MiB per-file cap. The small meter implementation meets the interaction requirements within that cap and adds no runtime dependency. Plotly remains in use for the live application.

Detail tables perform local search, outcome or section-field filtering, typed sorting and ten-row paging across included entries. They expose rule evidence and lineage on demand, including actual keyless contributors. The common resolver applies the default and maximum of 100 entries per detail section after filtering and ordering. The same bounded policy applies to nested contributors. Coverage lists available, filtered, included and excluded-by-limit counts. Aggregate schema and column statistics retain their full population. A limited prefix carries no statistical sampling claim.

The writer escapes HTML-significant characters and JavaScript separators in the embedded JSON. Business data reaches text nodes only. Navigation uses fixed section fragments. A restrictive content security policy hashes the packaged script and stylesheet and denies network resources, form submissions, embedded objects and base URI changes. Candidate validation compares the trusted shell byte-for-byte and validates metadata, section names, counts and strict JSON incrementally before publication. Viewing requires a local browser with JavaScript enabled.

Offline local Edge 159 verified Summary, Discrepancy, Detailed and a keyless Custom file in a network-disabled context. Observed checks covered chart hover, navigation, whole-section search, typed ordering, filtering, pagination, expandable lineage and contributors, inert markup and horizontal scroll in a narrow viewport. Poppler rendered pages from one-page and seven-page PDFs for layout review. The seven-page fixture used 24 mapped columns and long Unicode labels. The integrated Edge run also opened the downloaded Detailed HTML offline and verified cross-session and obsolete-reference refusal for production artifacts. [Visual writer tests](../../tests/integration/test_visual_reports.py) · [Integrated workflow evidence](../requirements/traceability-matrix.md#r14-integrated-workflow-evidence)

### Visual writer capacity

The 4 MiB per-file and 16 MiB bundle safeguards apply unchanged. HTML emits compact data incrementally. PDF builds a metered layout, retains native document state for final serialization and validates each staged page. HTML verifies its data payload without building a second parsed document tree. These costs are distinct from stored artifact bytes and the delivery path's whole-file encoding and browser copies. The deadline is cooperative.

The prior R16 conditions remain open. Default Detailed Excel at 10,000 records per side reached its working budget. Full CSV at 10,000 and 25,000 per side and Full JSON at 1,000 reached the per-file cap in the earlier fixture. Wide values can also exceed the HTML cap with the approved 100-entry limit. A generation that exceeds its budget fails without changing the stored reconciliation result or publishing a partial file. Hosted load and peak browser and delivery memory still require qualification.

These observations use Windows 11 10.0.26300, 12 logical processors, Python 3.12.6 and Polars 1.44.2. The keyed workload uses seven-digit IDs and nine alternating region keys, amounts with 18 fractional digits normalized to Decimal, and notes with 0–79 additional characters. Target IDs shift by the dataset size for indices divisible by 97. Target amounts increase by one when the resulting ID is divisible by 13. Region keys are invalid when the resulting ID modulo 503 is one. The default HTML detail limit was used. Scope is a separate preview measurement. Generation uses that preview and includes service planning, staging and integrity validation. Each row is one observation.

| Originals per side | Report | Values | Scope ms | Writer ms | Validation and publication ms | Generation ms | Artifact bytes | Embedded data bytes |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | PDF Summary | Original | 4.0 | 1,382.6 | 1,249.8 | 2,634.4 | 93,056 | — |
| 1,000 | HTML Summary | Original | 2.4 | 9.8 | 3.7 | 15.9 | 62,600 | 36,054 |
| 1,000 | HTML Detailed | Original | 45.2 | 686.7 | 52.6 | 781.0 | 2,202,592 | 2,176,046 |
| 1,000 | HTML Detailed | Both | 45.7 | 740.4 | 55.8 | 845.7 | 2,364,243 | 2,337,697 |
| 10,000 | PDF Summary | Original | 2.5 | 1,151.9 | 1,082.2 | 2,237.2 | 93,133 | — |
| 10,000 | HTML Summary | Original | 1.5 | 9.1 | 3.4 | 15.0 | 62,730 | 36,184 |
| 10,000 | HTML Detailed | Original | 59.1 | 1,087.8 | 77.4 | 1,223.5 | 3,282,363 | 3,255,817 |
| 10,000 | HTML Detailed | Both | 63.4 | 994.0 | 84.4 | 1,137.6 | 3,530,227 | 3,503,681 |
| 25,000 | PDF Summary | Original | 3.0 | 1,086.3 | 1,190.3 | 2,278.9 | 93,116 | — |
| 25,000 | HTML Summary | Original | 2.3 | 8.2 | 3.8 | 14.4 | 62,793 | 36,247 |
| 25,000 | HTML Detailed | Original | 146.4 | 1,144.0 | 100.7 | 1,379.9 | 3,502,078 | 3,475,532 |
| 25,000 | HTML Detailed | Both | 161.4 | 1,359.8 | 91.4 | 1,597.1 | 3,766,644 | 3,740,098 |
| 1,000 | Keyless HTML Detailed | Both | 16.3 | 118.8 | 12.6 | 147.7 | 373,683 | 347,137 |
| 100 | Wide HTML Detailed | Both | 22.8 | 111.6 | — | 136.4 | Per-file rejection | — |

The fixed HTML shell measured 26,546 bytes including its chart code, data wrapper and styles. No separate chart binary is embedded. The keyless workload cycles IDs modulo 10 and values modulo 120, adds target surplus values every 97 records and includes 100 groups and 100 contributors. The row-position width stress test uses 100 identical matched rows per side with a 24,000-character note plus its row number. Output reached the per-file cap during writing, before read-back and publication. The survey establishes that representative HTML reports can support the approved offline features within the current limit. Wider detail still needs capacity qualification or a user-selected smaller scope.

In separate 1,000-row synthetic runs with Both representations selected, sampled Windows process working set rose 6,393,856 bytes above the post-reconciliation baseline for Summary PDF and 8,462,336 bytes for Detailed HTML. Sampling targeted 5 ms and observed 79 and 42 samples respectively from before preview through publication. These are process-level observations. They omit simultaneous sessions, browser delivery and transient peaks between samples.
