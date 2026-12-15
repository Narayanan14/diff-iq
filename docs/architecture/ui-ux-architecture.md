# UI and UX architecture

Streamlit presents application state and submits explicit workflow commands. Presentation owns labels, navigation, formatting and widget state. Services own validation, session transitions, execution, result queries and export orchestration. Core reconciliation and classification stay outside presentation. Use the existing composition boundary to wire services and adapters. [R18](../requirements/R18-ui-ux-design.md) · [Session integration](session-and-state-management.md#streamlit-reruns-and-application-integration)

## Home and navigation

Home provides actions for new reconciliation, configuration import and exploring synthetic sample datasets. Link getting-started guidance, comparison mode and rule explanations, an example workflow, repository and issue reporting links, and application version. Present hosted and local processing, session loss and clearing, and sensitive export guidance. Show the privacy notice before upload. Disable explicit session clearing during active reconciliation or export generation and explain which operation is keeping it unavailable. Re-enable the normal confirmation after active work completes, fails or safely terminates. Render availability from session state, with the command enforced at the application boundary. [Approved clearing design](session-and-state-management.md#active-operation-clearing--m-06)

Guide the user through five steps with current, complete and incomplete indicators. Preserve valid session state when navigating back. Evaluate changed prerequisites before advancing. Provide independent result navigation when a completed result is available, even if a new setup is incomplete or a later attempt fails.

## Guided workflow

| Step | Presentation and service interaction |
| --- | --- |
| 1. Data Sources | Show independent source and target upload, format verification and parser settings, including worksheet discovery and approved selection behavior. Show metadata and ingested preview, with detailed profiling on demand per side. Dataset service manages reparse, diagnostics and version changes. Per side, separate selection, draft, applied settings, attempt and current version. Upload and rerun do not parse. Present Ingest Data, Apply & Re-ingest, discard and retry, actual published counts, BOM/delimiter evidence and actionable blockers. Pending drafts block Run without stale-marking a retained result. |
| 2. Comparison Setup | Present mode, schema policy, differences, mappings and explicit exclusions, and applicable key selection. Keep recommended keys informational until selected. Show mapping conflicts and key validation without hiding role interactions. Key controls are inapplicable to row-position and keyless modes. |
| 3. Rules and Preprocessing | Present independent deduplication and preview, normalization, configured data types, comparison rules, rounding, absolute and relative tolerance, temporal rules and null handling as applicable. Distinguish a proposed deduplication preview from execution. Show position-shift warnings and incompatibilities where applicable. |
| 4. Review and Validation | Show effective input and settings summary, acceptance controls, blockers, warnings, pending preparation checks and resource guidance. Allow configuration download. Render pending checks explicitly and enable preparation only after preliminary checks pass. |
| 5. Execute Reconciliation | Require explicit initiation. Show actual current/completed stages, elapsed time, preparation checks and terminal status. Prevent duplicate requests and edits affecting the ongoing run. Allow cancellation only if safely supported. Navigate to the newly completed result on success and surface actionable diagnostics on validation or execution failure. Display percentages or estimates only with a reliable basis. |

## Independent result views

| View | Components and authoritative data |
| --- | --- |
| Dashboard | Execution overview, reconciliation summary and metrics, outcome distribution and independent side-accountability views, schema comparison, applicable column statistics, and quality/preprocessing. Show stored acceptance and criteria separately from execution status. Label undefined applicable metrics `N/A` and distinguish mode-inapplicable measures with contextual explanations. Render a defined zero as numeric. Provide drill-down linked to the selected result and appropriate category or filters. |
| Detailed investigation | Mode-appropriate categories, record and column views, original and normalized values and applied rules. Show paired details where applicable, complete original side-only records, key and duplicate evidence, conversion contexts and independent deduplication audit. Keyless shows occurrence groups, counts and original contributors. Use result-scoped filters, search, sorting and pagination and keep original references available. |
| Export & Reporting | Execution Overview, Report Configuration, Report Customization and Generate & Download. Direct entry starts with Complete Results. Dashboard and applicable investigation shortcuts prepopulate context and investigation starts with Filtered Results. Preview scope, counts and coverage. Surface progress, safe retry and outdated artifacts. Repeat download uses the retained bundle. R18 owns final application-wide styling. [R14](../requirements/R14-report-generation-and-export.md) |

R13 opens Column Analysis for paired modes and Group Analysis for keyless. The active section and tab request only their own projection. Browser table selections resolve through the displayed page's stable identity order. The table key binds the execution, query, page and row identities. Scope changes reset paging and fence obsolete events while section preferences survive section switches. Dashboard handoffs are validated against the retained result before the destination is applied. See the [R13 defaults](../requirements/R13-detailed-mismatch-analysis.md#configuration-and-defaults).

All views use a session-authorized result ID. Keep result metrics and acceptance consistent across views and exports. Queries apply scope before pagination. [R12](../requirements/R12-results-dashboard.md) · [R13](../requirements/R13-detailed-mismatch-analysis.md) · [Export architecture](export-architecture.md)

## Stale-result experience

Show a persistent text indication such as **Previous result — inputs or settings changed** on the dashboard, investigation and export views when the latest successful result is stale. Display its execution ID or time, input versions with filenames and applicable worksheets, and effective execution options. Display current active inputs and settings under separate labels. Keep the stale result’s original data, metrics and verdict accessible for investigation and export. Direct the user to Review and Run for results reflecting current inputs.

A failed new attempt shows its own diagnostics and the available previous result with that result’s existing freshness and successful execution status. If resource constraints evict the result, explain that prior investigation and export are unavailable and that rerunning can produce a new result. Clear unavailable references and report selections instead of rendering partial details. Filters, sort, page changes and export preferences leave freshness intact. [Decision 21](../requirements/open-decisions.md#resolved-decisions) · [Latest-result retention](session-and-state-management.md#latest-result-retention)

## Advanced control discoverability — M-05

| Control | Recommended placement and presentation |
| --- | --- |
| Acceptance thresholds | Review and Validation shows the acceptance mode and a short criteria summary. Keep Informational as default. When Configurable is selected, reveal applicable thresholds and Boolean exclusion permission alongside validation feedback. Explicitly identify inapplicable criteria and explain undefined evidence according to Decision 64. |
| Numeric tolerances and ANY/ALL | Present absolute and relative tolerances beside the applicable numeric comparison rule in Rules and Preprocessing. When both are enabled for the applicable rule, show the ANY/ALL control next to them. Use approved semantics and defaults. Keyless mode identifies prohibited numeric and temporal tolerances without silently changing settings. |
| Raw CSV opt-in | Place it within applicable CSV settings, next to the spreadsheet-safe default and a clear warning that opening raw CSV in a spreadsheet can execute formula-like values. Require explicit selection. |

M-05 is addressed at the presentation design level. Validate discoverability, keyboard operation, conditional controls and warning comprehension before implementation is considered verified. Prefer progressive disclosure that keeps required settings and blockers visible. [R10](../requirements/R10-comparison-rules-and-tolerances.md) · [R12-FR-008](../requirements/R12-results-dashboard.md#functional-requirements) · [R17-FR-006](../requirements/R17-security-and-data-privacy.md#functional-requirements)

## Presentation components and accessibility

| Component family | Responsibility |
| --- | --- |
| Input and preview | Dataset selectors, parser forms, worksheet selection, paginated or sliced dataset preview, and basic or detailed profiling summaries. |
| Setup and rules | Schema comparison, mapping and exclusion selectors, key selection, deduplication preview, normalization and comparison rule forms. |
| Workflow feedback | Validation messages with corrective actions, actual execution progress, stale and eviction notices, and empty, expired, failed or unavailable states. |
| Results and export | Metric cards and distributions with supporting data, mode-aware investigation filters and paginated tables, export configuration and download state. |

Use light mode as the default direction and preserve the proposed navy and teal palette. Prioritize desktop and laptop, with practical stacking and scrollable tables at narrow widths. Keep labels and contextual help clear, pair status color with text, and provide readable chart labels and supporting data. Prefer stable native Streamlit components with limited custom styling. Validate keyboard access, contrast, responsive behavior and dark appearance where supported. Detailed layouts, logo, final branding and widget feasibility remain design and validation work. [R18 visual and accessibility requirements](../requirements/R18-ui-ux-design.md#non-functional-requirements)
