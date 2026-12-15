# Export architecture

[Decision 67](../requirements/open-decisions.md#decision-67--r14-export-and-reporting) approves the product behavior. The implementation conditions below apply to [R14](../requirements/R14-report-generation-and-export.md). R14 remains Not Started and Not Tested. The review baseline is revision 0dbff14, with retained R11 results, R12 metrics and acceptance, and the corrected R13 investigation experience.

## Orchestration and adapter contract

1. Presentation submits a result-bound intent to the shared export page. Direct navigation starts with Complete Results. Investigation shortcuts carry applicable section, query, search, sort and value settings and start with Filtered Results. A dashboard shortcut carries its applicable context.
2. The application service validates the immutable settings and authorizes the result by execution ID and session. Resolve mode, presets, required columns, format eligibility, scope and filter applicability. Plan and count work with an independent preview budget.
3. Resolve each selected relation across the full applicable population. Apply R13 filter and sort semantics with stable identity as the final tie-breaker. Resolve available and filtered counts before applying per-section limits. Preview selected counts and explain the coverage denominator. Report filtered selection coverage alongside available-to-selected counts. Track group entries and included contributor records separately. A valid request with zero detail entries still reports the zero counts.
4. Claim the session export slot and pin the result, its evidence and settings. Revalidate preview identity and resource reservations at admission. Apply download, staging and prior-bundle overlap budgets. Pass only authorized sections, typed metadata and bounded projections to the selected adapter.
5. Generate into private staging. Account for actual resource usage and check completion, encodings, counts and checksums before publication. At publication recheck result, owner, operation and artifact association. A result slot replacement or eviction revokes old access and prevents late publication even when a candidate still holds pinned evidence.
6. Publish one complete bundle, retain it for repeat downloads and mark it outdated if settings change. Preserve the previous bundle after a failed generation where capacity permits and keep reconciliation status and result intact. Clean up candidates, leases and reservations on every terminal path.

### Shared query and evidence boundary

Reuse R13's typed query intent, relation predicates, ordering and identity resolution from the application layer. Its widget rows and page endpoints have preview and payload bounds. Plan an ordered projection once per selected section and hydrate bounded batches with full typed values from the pinned originals and prepared operands. Budget exact searches, sorting and long cell expansion before hydration. Browsing one page never bounds the export. Filters apply only to compatible sections.

Use the canonical result summary for aggregate metrics, dispositions, quality, schema and acceptance. Publish counts for differing units separately, including pairs, cells, groups, attributed occurrences, contributor records, diagnostics and distinct affected originals. Exporters only render evidence. Use the authoritative outcome code and the shared R11 explanation path for derived presentation facts, including pre-rounding differences and rounded operands. The foundation must establish evidence parity with a field inventory and verify which rule facts are retained versus derived. If a required execution-time fact cannot be projected reliably from the pinned result, extend its result contract before enabling that detail.

Expose one sanitized applied-configuration projection built from result-owned settings, input parsing settings, effective mapping, resolved keys, rules, normalization, deduplication and acceptance policy. Allowlist metadata and diagnostic fields. Project comparison operands and lineage with explicit side, record IDs, original and applicable working locations, original input associations and composite key components. Cell entries add column identity. Group entries link to actual contributors and their original dispositions. Protect mandatory fields under customization and limit nested hydration as well as top-level entries. Preserve report-time stale or previous-success context separately from the stored result status.

## Format adapters

| Format | Design and implementation conditions |
| --- | --- |
| Excel | Use XlsxWriter with a dashboard Overview and applicable detail sheets. Preflight 1,048,576 rows including headers, 16,384 columns, 32,767 characters per cell and the writer's sheet naming and string constraints. Check writer error codes and validate the closed workbook. Partition rows predictably within resource limits and reject unsupported width or values. Use explicit string writes for untrusted text and disable automatic formula and URL conversion. Preserve leading zeros and values beyond native Excel precision as documented text. Define an unambiguous null/empty convention. Compare normal mode with disk-backed constant-memory row order. Constant-memory tables are unavailable and merges and row edits are constrained. Prototype standard autofilters, freeze panes, styled outcome cells and chart references to bounded aggregate ranges together in one workbook. Budget temporary XML, final ZIP, retained bundle and download delivery. [XlsxWriter memory behavior](https://xlsxwriter.readthedocs.io/working_with_memory.html) · [Excel specifications](https://support.microsoft.com/en-us/office/excel-specifications-and-limits-1672b34d-7043-467e-8e27-269d656771c3) |
| CSV and ZIP | Write bounded batches with proper dialect quoting, independent provenance and strict encoding. Define and test a reversible null/empty convention or explicitly document reader interoperability and which applications lose the distinction. Quoting alone is insufficient for spreadsheet safety. Protect all untrusted cell text including headers and metadata. Raw mode requires deliberate selection and a warning. Fail unsupported characters or dialect conflicts before publishing. Use generated safe member names, verify collisions and inspect the ZIP manifest, checksums and entry counts. Account for CSV files and ZIP coexisting in staging and retention. [OWASP CSV guidance](https://owasp.org/www-community/attacks/CSV_Injection) |
| JSON | Incrementally emit one versioned UTF-8 document with strict numeric validation. Use a documented typed representation for lossless precision through common JSON consumers, such as tagged exact decimal text and exact rational numerator/denominator where needed. Preserve true Boolean and null, distinguish empty text, encode temporal domain and ISO 8601 values, and preserve structured keys. Reject non-finite numbers as JSON numeric tokens. Define exact encodings and round-trip fixtures before freezing the schema. |
| PDF | Prototype ReportLab paragraph wrapping, repeated headers, wide and long summary tables, page numbering, Unicode/font coverage and oversized content at A4. Render embedded static charts using ReportLab graphics as a candidate on stored metrics. Plotly image export would require Kaleido and compatible Chrome, which are outside the resolved environment. Budget layout and handle layout failure explicitly. [ReportLab tables](https://docs.reportlab.com/reportlab/userguide/ch7_tables/) · [Plotly static image requirements](https://plotly.com/python/static-image-export/) |
| HTML | Package trusted local code, styles and one embedded Plotly bundle. Build tables from bounded data without injecting untrusted markup. Escape text, attributes, and embedded script data in their respective contexts. Keep user data out of executable script interpolations and validate all chart rendering inputs. Verify offline viewing from a local file with no network calls, including asset loads. Budget encoded bytes, aggregate tables, browser parse and DOM overhead in addition to the approved 100-entry maximum and bounded contributor records. [Plotly HTML embedding](https://plotly.com/python/interactive-html-export/) |

## Mode, format and scope applicability

| Format | Summary | Detailed | Discrepancy | Custom |
| --- | --- | --- | --- | --- |
| Excel | Yes | Yes | Yes | Yes |
| CSV | Yes | Yes | Yes | Yes |
| JSON | Yes | Yes | Yes | Yes |
| PDF | Yes | Unavailable | Unavailable | Summary sections only |
| HTML | Yes | Bounded detail | Bounded detail | Bounded detail when selected |

Use the [R14 limits and defaults](../requirements/R14-report-generation-and-export.md#configuration-and-defaults) for both Complete Results and Filtered Results. Complete Results identifies the underlying scope. A limited output discloses its inclusion and coverage. Apply nested record limits within each applicable section, with sufficient group/contributor associations for every included record. Use stable group and original order for contributor selection. Aggregate or shared metadata do not replace contributor detail required for an included record, and reports disclose any partial contributor lists.

Key-based reports may carry business key components, paired detail and applicable cell outcomes. Row-position reports carry applicable paired and cell evidence and independent deduplication without business keys. Keyless reports carry actual signature groups, exact and rule-based occurrence attribution, surplus, and selected contributor references. Independent audit applies across modes. Conversion exclusions remain distinct from valid keyless groups. Discrepancy excludes successful match categories and successful deduplication by default. If explicitly selected, their labels preserve their original meaning.

## Resource and delivery conditions

Estimate rows, cells, unique groups, nested records, metadata, text widths, encoded bytes, sorting work, writer overhead, temporary files, compression and simultaneous retained assets. Separate preview cost from generation and delivery. Stage under session ownership, meter during writes and reserve across concurrent sessions. Cooperative cancellation and deadlines can be checked between bounded units. A single sort, compression, document layout or native-library call may outlive that deadline. Claim interruptibility only after testing it on the supported runtime. Keep reservations and leases until work terminates safely and block late publication. R16 qualifies actual capacity and R17 verifies the controls across the completed application.

Validate download delivery early on the locked Streamlit version. Direct download data is materialized in memory and the installed static media read does not apply DiffIQ session authorization. Session bookkeeping for media is insufficient for the R14 owner-only download contract. Verify an owner-checked delivery mechanism and measure data copies and rerun behavior before wiring real export bytes. A session-scoped component transfer is a candidate subject to transport, payload and hosting proof. If a service or deployment change is needed, seek architectural approval before adopting it. [Streamlit download API](https://docs.streamlit.io/develop/api-reference/widgets/st.download_button) · [Session lifecycle](session-and-state-management.md#lifecycle-and-cleanup)

## Design readiness

**Ready with conditions.** R11 supplies the version-bound plan, original and prepared evidence, canonical classifications and summary. R12 consumes the published metrics and acceptance rather than deriving them from visible rows. R13 supplies corrected result-bound query and lineage semantics. Existing session guards, result retention and admission establish ownership patterns. Export-specific leases, reservations, publication, authorized retrieval and expiry remain implementation work.

| Severity | Finding | Condition |
| --- | --- | --- |
| High | Standard download delivery does not establish session authorization or a bounded memory envelope. | Prove owner-checked delivery and revocation, including two-session checks and reruns, in the foundation checkpoint. |
| High | R13 pages and previews are lossy or bounded for interaction. Full-data export needs a distinct hydration contract. | Inventory pinned data and explanation coverage, share query semantics, enforce typed full values and account for nested expansion and sorting before writer work. |
| High | Result replacement, clear and eviction have no shared export transaction. | Pin evidence and publish conditionally, coordinate active guards and safely release staged resources on any failure, expiry or abandonment. |
| High | Spreadsheet precision and cell limits, HTML browser memory, and exact JSON and CSV interoperability can prevent faithful output. | Put encodings and writer/browser compatibility behind preflight and artifact validation. Reject unsatisfiable requests. |
| Medium | Static PDF charts and worksheet layout have runtime and dependency trade-offs. | Test writer capabilities with synthetic fixtures under the locked environment before selecting options. XlsxWriter and ReportLab need direct locked dependencies during implementation. Jinja2 is transitive and requires an explicit declaration if imported directly. |
| Medium | Candidate timeout and cancellation semantics depend on writer and framework interruptibility. | Bound work cooperatively and validate late-publication and shutdown behavior before making timeout or cancellation claims. |
| Low | Report counts and labels can be misunderstood where group and record units differ. | Show units, denominators and nested coverage, and check empty, all-ineligible and limited scopes. |

### Implementation checkpoints

| Checkpoint | Scope and exit evidence |
| --- | --- |
| Common engine and data foundation | Implement request validation, applicability, canonical metrics, sanitized pinned metadata, exact typed projections, section counts and contributor budgets. Prove admission, publication and owner-checked download feasibility here. Cover R14-AC-002–005, 012–017 at the contract level. |
| Excel, CSV, JSON and ZIP | Freeze physical encodings with round-trip fixtures and validate single-workbook layout, row partitioning, manifest checksums, independent files and strict JSON. Cover R14-AC-001, 005–009 and 014. |
| PDF and HTML | Verify paginated summaries, static charts, offline interactions, bounded contributor detail, safe text and full aggregate parity. Cover R14-AC-001, 010–011, 014 and 016. |
| Export UI and integrated verification | Exercise direct navigation and contextual intents, settings freshness, failures, retry, session clear, stale result export and repeat download on the real runtime. Verify all applicable R14 criteria. |

For parity tests, compare reports with independently derived fixtures and the retained result for every mode, zero populations, matched and retained conversion-error pairs, rejected keys, duplicate dispositions and exact-first keyless attribution. Compare preview counts and the ordered export against a multipage query and stable ties, including nested caps and precision boundaries. Reopen artifacts with independent readers or validators and inspect output protections with inert synthetic data. Verify malformed or oversized requests, insufficient capacity, stale/failed prior executions, replacement races and partial writer failures. Use browser checks for standalone HTML, session-scoped downloads and actual reruns. Hosted load, framework behavior under offered peak load and comprehensive security verification belong to their designated qualification stages.

## Undefined metrics and L-02

| Logical state | Example | Rendering and serialization |
| --- | --- | --- |
| DEFINED | 0% with positive denominator | Use the stored numeric value. |
| UNDEFINED | Overall rate after an empty comparison population | Human-readable rate displays `N/A`. Machine-readable output clearly distinguishes it from a number. |
| NOT_APPLICABLE | Paired rate in keyless comparison | Include the status for every in-scope mode-inapplicable metric, without a numeric value. |

Use the three approved logical states for every metric in the selected machine-readable report scope. For example, a real zero carries DEFINED and numeric zero, a zero-denominator rate carries UNDEFINED and no numeric value, and a paired rate in keyless mode carries NOT_APPLICABLE and no numeric value. A reason such as ZERO_DENOMINATOR can explain an undefined rate. Metrics outside the selected scope may be omitted. Preserve the matrix’s detailed-content restrictions. Validate equivalent encodings in tabular formats and manifests and verify human-readable `N/A` separately. No undefined or inapplicable metric becomes zero, 100%, or automatic criterion success.

L-02 is **approved and incorporated** as decision 23. Logical states and in-scope inclusion are fixed. JSON field names, status representation in tabular formats and other physical encodings remain subject to design and validation. Decision 64 defines configurable acceptance and column conversion-error denominators. [R11 metric formulas](../requirements/R11-reconciliation-engine.md#metric-formulas) · [R14-AC-009](../requirements/R14-report-generation-and-export.md#acceptance-criteria) · [Audit findings](README.md#deferred-audit-findings)

## Ingestion lineage and Excel error encoding

Preserve the authoritative detail scope and original reference fields from decision 37, including logical record and physical line span for delimited input and worksheet row/cell where applicable for Excel. For preserved Excel errors include original code and distinct EXCEL_CELL_ERROR reason as applicable. Preserve the source value kind and diagnostic distinction from text and null through safe export encoding, without changing eligibility, metrics or verdict. Physical report encodings remain subject to verification.
