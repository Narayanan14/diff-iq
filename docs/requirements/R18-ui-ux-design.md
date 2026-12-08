# R18 — UI/UX Design

## Approval status

Approved. Implementation is Not Started. Verification is Not Tested.

## Objective

Provide a professional, intuitive guided reconciliation experience for technical and non-technical users.

## Scope

Home, the five primary workflow steps, independent result views, configuration management, state and usability in Streamlit.

## Functional requirements

- **R18-FR-001** — Home and sample data. Provide actions to start a reconciliation, import a configuration, explore synthetic sample data, and open getting-started and privacy guidance.
- **R18-FR-002** — Data Sources step. Provide independent source and target uploads, format selection or applicable detection, worksheet selection, parser configuration and ingestion. Show basic information and previews with detailed profiling on demand. Show sides together when width permits. Separate upload selection, parsing draft, applied settings, attempt and current dataset. Provide Ingest Data, Apply & Re-ingest, discard and retry per side as applicable. Upload and ordinary rerun do not start ingestion.
- **R18-FR-003** — Comparison Setup step. Provide mode selection and explanations, schema comparison with Strict and Flexible policies, name matching preferences, automatic and manual mapping, explicit exclusions, key selection, recommendations and validation. Hide or disable key-specific controls in row-position and keyless modes when irrelevant.
- **R18-FR-004** — Rules step. Provide independent deduplication settings and preview, remaining duplicate-key policies, global and per-column normalization, conversion failure policy, numeric and temporal tolerances, rounding and null comparison. Put advanced settings in expandable sections. Deduplication preview uses the separate R08 preparation operation without running reconciliation and becomes stale when its inputs or relevant settings change.
- **R18-FR-005** — Review and Validation step. Show data summaries, mode, schema policy, mappings, exclusions, keys, deduplication and normalization settings, comparison rules, acceptance configuration, and applicable resource checks. Distinguish blocking errors and warnings, give corrective guidance, and allow active configuration download. Distinguish pending data-dependent checks from passed and failed checks. Allow preparation when preliminary validation passes.
- **R18-FR-006** — Execute Reconciliation step. Show current and completed stages, elapsed time, status and applicable diagnostics. Prevent duplicate run requests and edits affecting the active execution. Offer cancellation only when safe and navigate to results after successful completion. Keep failure and cancellation distinct from success. Show data-dependent `VALIDATION_FAILED` and its diagnostics when preparation blocks before matching. Do not navigate to a successful result.
- **R18-FR-007** — Workflow navigation. Show current, complete and incomplete steps. Allow going back without unnecessary state loss. Validate required settings before advancing and revalidate dependencies after upstream changes. Allow correction without restarting the full workflow.
- **R18-FR-008** — Configuration management. Provide applicable import, download, review, edit, reuse and reset actions throughout the workflow. Show compatibility and unsaved changes. Require confirmation before replacing an existing configuration under R15.
- **R18-FR-009** — Independent result navigation. After success, offer independent Results Dashboard, Detailed Investigation, and Reports and Exports views without rerunning reconciliation.
- **R18-FR-010** — Results dashboard. Use R12 for overview, KPIs, record distribution, independent side accountability, schema and column statistics, data quality and preprocessing, acceptance verdict and drill-down. Distinguish status from acceptance and show undefined rates as `N/A` with inapplicable metrics clearly identified.
- **R18-FR-011** — Detailed investigation. Use R13 for outcome categories, record and column views, original and normalized values, duplicate and conversion diagnostics, deduplication audit, keyless occurrence groups, filters, search, sort and pagination. Use consistent outcome indicators and original record traceability.
- **R18-FR-012** — Reports and exports. Use R14 for type, format, scope, category and column selection, original and normalized preferences, wide and long layouts, filtered exports, progress, download and errors. Show compatible options and format limits, warn about sensitive exports and preserve mandatory traceability.
- **R18-FR-013** — Workflow reset and reuse. Allow new reconciliation and configuration reuse. Confirm destructive reset and session clearing. Explain that browser refresh, closure or session expiration can lose active state. Disable explicit session clearing during active reconciliation or export generation, explain why it is temporarily unavailable, and re-enable it after those operations complete, fail or safely terminate. Keep the normal confirmation.
- **R18-FR-014** — Help and documentation links. Explain modes, schema, mappings, keys, deduplication, normalization, numeric and temporal tolerances, nulls, acceptance and metrics. Supply representative examples, getting-started guidance, synthetic samples, security information, app version, and repository and issue reporting links.
- **R18-FR-015** — Empty, warning and error states. Show meaningful states and corrective actions for missing datasets, invalid uploads, ingestion errors, missing settings, invalid mappings or keys, unresolved schema, resource limits, execution failure, empty investigation, export failure and session expiration. Show the R02 blank-input blocker, header-only warning and formula-cache recovery guidance for the affected dataset. Never expose raw internal stacks.

### Non-functional requirements

- **R18-NFR-001** — Progressive disclosure. Use a guided workflow with independent result navigation and separate essential from advanced settings. Keep optional advanced controls from obstructing straightforward reconciliation.
- **R18-NFR-002** — Responsive layout. Prioritize desktop and laptop. Support tablet where practical. Use stacked layouts, scrollable tables, readable controls, and accessible navigation for basic mobile usability. Avoid requiring wide tables to fit narrow screens or ordinary controls to scroll unnecessarily.
- **R18-NFR-003** — Accessible presentation. Use readable text, appropriate contrast, descriptive labels, text in addition to color for statuses, meaningful chart labels and supporting data, and clear warnings and errors. Support keyboard navigation where the framework permits. Avoid unverified formal accessibility claims.
- **R18-NFR-004** — Streamlit compatibility. Prefer stable native Streamlit components where appropriate. Use custom presentation when it clearly helps usability, avoid fragile undocumented styling, and keep presentation separate from engine processing.
- **R18-NFR-005** — Visual design and themes. Use a professional, minimal, data-oriented presentation with light as the default visual direction. Support dark appearance where practical and compatible. Keep charts, tables and statuses readable in supported themes. Dark-theme parity requires validation.

## Configuration and defaults

Use light as the default visual direction. The following palette and the logo concept of two datasets with a reconciliation or verification symbol are design proposals.

| Role | Proposed color |
| --- | --- |
| Primary brand | Navy `#172554` |
| Primary action | Blue `#2563EB` |
| Supporting emphasis | Teal `#0D9488` |
| Success | Green `#15803D` |
| Error or mismatch | Red `#DC2626` |
| Warning | Amber `#D97706` |

Final logo, typography, spacing, component styling, and supported dark appearance await validation.

## Business rules

- **R18-BR-001** — Approved defaults and explicit choices. Preserve approved ingestion, preview, mode and rule defaults. Do not silently select recommended reconciliation keys or enable destructive normalization or deduplication. Keep Informational acceptance as default, Strict blocking conversion as default, and surface keyless null equality restrictions without silently overriding user settings.
- **R18-BR-002** — Validation gate. Require successful preliminary validation before enabling execution preparation. Present data-dependent checks as pending until completed. Apply R11’s mandatory preparation gate before matching. Report and continue cannot bypass a required successful conversion under Strict schema validation. Block reconciliation while parsing settings remain unapplied or the current applied ingestion has failed. Prevent duplicate active ingestion requests and stale publication.
- **R18-BR-003** — Result validity and separate state. Distinguish active mutable settings, effective execution snapshot, existing result and view preferences. On input replacement, reparse or execution-affecting configuration change, invalidate readiness as applicable and mark the retained result stale. Show its previous inputs and execution settings separately from the current setup. Keep only the latest successful result while resources permit and allow investigation and export against its own snapshot and provenance. Filters, sorting, pagination and export preferences leave result freshness unchanged. Guide the user to rerun explicitly and notify them if resource constraints require eviction. Unapplied parsing edits do not change the dataset or stale the retained result. Applying a changed parse setting does both through the affected-side R02 transition.
- **R18-BR-004** — Synthetic examples and privacy guidance. Use synthetic samples without real sensitive data. Apply R17’s privacy notice before upload and make hosted server-side processing, local operation, and session and export risks clear.

## Validation and error handling

Show applicable blocking errors and nonblocking warnings before execution. Preserve R11’s immutable result and status semantics and R15’s configuration replacement and reuse rules.

## Examples and edge cases

- A quick reconciliation uploads two compatible files, reviews automatic mappings, selects a key, reviews validation, and launches. Advanced rules stay available and collapsed where appropriate.
- Editing a tolerance after a completed execution marks the existing result as based on an earlier configuration. Export uses that execution’s snapshot.

## Configuration compatibility feedback

Show unresolved imported worksheet and format bindings and the available explicit correction paths under [Decisions 46–48](open-decisions.md#m-03-resolution). Show incompatible active rules as blocking issues. Dormant settings can become applicable again and then require revalidation.

## Acceptance criteria

- **R18-AC-001** — Home and quick workflow. Open home actions, privacy information and synthetic examples. Walk through all five steps using compatible data and default settings, reviewing mappings and explicitly selecting a recommended or manual key. Verify optional controls can stay collapsed and no automatic key selection, destructive normalization or deduplication is applied. (R18-FR-001, R18-FR-002, R18-FR-003, R18-FR-004, R18-FR-005, R18-FR-006, R18-NFR-001, R18-BR-001, R18-BR-004)
- **R18-AC-002** — Data Sources defaults. Upload source and target independently. Verify format and worksheet handling, independent parsing, ingestion, previews and on-demand detailed profiling. Check approved R01–R03 defaults including 100 preview records, and verify side-by-side data where width permits. Exercise initial explicit ingestion, one-side draft/edit/discard/apply, retry, and ordinary reruns. Verify current counts, BOM and delimiter evidence, warnings and actionable errors without fabricated counts. (R18-FR-002, R18-BR-001, R18-NFR-002)
- **R18-AC-003** — Mode-aware Comparison and Rules. Switch among modes, review schema and key guidance, change mappings and exclusions, and exercise deduplication preview, normalization and tolerance controls. Verify irrelevant key controls are unavailable, keyless null equality restrictions are explicit, and approved defaults remain intact. (R18-FR-003, R18-FR-004, R18-BR-001)
- **R18-AC-004** — Review, gates, and progress. Verify all review settings and the distinction between resource or validation blockers and warnings, with configuration download. Attempt execution with a blocker and verify it is prevented. In a valid run, verify stages, elapsed time, status and diagnostics, no duplicate request or execution-affecting edits, and dashboard navigation only on success. Verify safe cancellation is conditional. Verify Review displays conversion-dependent checks as pending without a premature compatibility pass. Start preparation once preliminary checks pass and verify mandatory data-dependent failures produce `VALIDATION_FAILED`, with no matching or completed result. (R18-FR-005, R18-FR-006, R18-BR-002, R11-BR-002)
- **R18-AC-005** — Backtracking and revalidation. Go backward from Review and edit input or mapping settings. Verify applicable earlier settings remain, dependencies revalidate, and the workflow indicates current, complete and incomplete stages without requiring a restart. (R18-FR-007, R18-BR-002)
- **R18-AC-006** — Configuration workflow. Import a saved configuration while settings exist, verify compatibility and unsaved state, cancel and repeat with confirmation, and verify R15 replacement semantics. Edit, download, reset and reuse settings in the workflow. (R18-FR-008)
- **R18-AC-007** — Result navigation and dashboard. Switch among the three result views without a run. Compare the dashboard counts, drill-down and charts against the authoritative result, including side totals, verdict versus status and distinct `N/A` and zero. (R18-FR-009, R18-FR-010)
- **R18-AC-008** — Investigation tools. Exercise applicable paired, column, duplicate, conversion, audit and keyless views. Verify original and normalized modes, combined filters, search, sorting, pagination, text and visual indicators, and original references. (R18-FR-011, R18-NFR-003)
- **R18-AC-009** — Report controls. Exercise type, format, scope, category and column selectors, original or normalized values and wide or long layouts. Verify mode and format restrictions, filtered scope and mandatory identifiers, export progress, download and failure messages, and sensitive-data warning. (R18-FR-012)
- **R18-AC-010** — Stale results, reset and reuse. After execution, replace or reparse an input and change an execution-affecting setting in separate trials. Verify stale indication, the separate active and previous contexts and rerun guidance. With resources available, investigate and export the stale result and verify both use its own versions and snapshot. Change filters, sorting, pagination and export preferences and verify those changes leave freshness and execution unchanged. Simulate eviction and verify notification and unavailable result access. Verify new execution is explicit, new-workflow configuration reuse works, destructive resets require confirmation, and session-loss guidance is visible. Verify that clearing is disabled with an explanation during reconciliation and during export generation, then becomes available with confirmation after terminal outcomes. Verify an unapplied parsing edit blocks execution but leaves the retained result fresh. Apply it and verify the result becomes stale with its original provenance. (R18-FR-013, R18-BR-003, R11-BR-009, R16-FR-007)
- **R18-AC-011** — Layout, accessibility, and framework. Review desktop and narrow layouts and tablet where supported. Verify wide tables can scroll, ordinary controls remain readable, charts have data labels and text statuses supplement color, and available keyboard navigation works. Check readable supported themes and stable native or justified custom Streamlit controls separated from processing logic. (R18-NFR-002, R18-NFR-003, R18-NFR-004, R18-NFR-005)
- **R18-AC-012** — Privacy, help and failure states. Verify pre-upload privacy guidance and help for each listed concept, version and repository and issue links. Exercise every listed empty, warning and error case and verify actionable guidance without raw stacks. (R18-FR-014, R18-FR-015, R18-BR-004)

## Dependencies

[R01](R01-data-source-selection.md), [R02](R02-data-ingestion-and-parsing.md), [R03](R03-data-preview-and-profiling.md), [R04](R04-comparison-modes.md), [R05](R05-schema-comparison.md), [R06](R06-column-mapping.md), [R07](R07-key-selection-and-validation.md), [R08](R08-duplicate-handling.md), [R09](R09-data-normalization.md), [R10](R10-comparison-rules-and-tolerances.md), and [R11](R11-reconciliation-engine.md) for workflow inputs and execution, [R12](R12-results-dashboard.md), [R13](R13-detailed-mismatch-analysis.md), and [R14](R14-report-generation-and-export.md) for results, [R15](R15-configuration-persistence.md) for configuration lifecycle, [R16](R16-performance-and-scalability.md) for resource and progress behavior, and [R17](R17-security-and-data-privacy.md) for privacy and security.

## Future enhancements

Guided interactive product tours, personalized workspaces, saved UI preferences, historical reconciliation navigation, advanced mobile layouts, collaborative investigation, and AI-assisted configuration guidance.

## Open technical decisions

Finalize visual identity, typography, spacing and component design. Validate dark appearance, responsive and keyboard behaviour within Streamlit, and the presentation of pending checks under the approved R11 validation gates. Validate the presentation of stale results and eviction notices under the approved latest-result retention policy.
