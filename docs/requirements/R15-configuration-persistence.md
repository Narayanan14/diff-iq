# R15 — Configuration Persistence

## Approval status

Approved. Implementation is Not Started. Verification is Not Tested.

## Objective

Let users save, reuse, import, validate, and modify reconciliation configurations without rebuilding the same settings for each dataset pair.

## Scope

Session-scoped editable configuration and portable JSON files. Execution results and their effective configuration snapshots remain governed by R11.

## Functional requirements

- **R15-FR-001** — Portable JSON files. Download the active configuration, upload a saved configuration, reuse it with new datasets, edit it, and download a revised or new file.
- **R15-FR-002** — Ingestion and preparation settings. Persist applicable expected source and target formats and worksheet names, independent parsing settings, header options, delimiter, encoding, quote and escape settings, empty-row and footer handling, and preview and profiling preferences. Include applied encoding selection, automatic/manual/None delimiter selection, quote/escape/doubled-quote controls, formula mode and Excel error policy when applicable. Distinguish settings from observed BOM, detection and ingestion evidence.
- **R15-FR-003** — Comparison, schema, and key settings. Persist mode, schema policy, column name case sensitivity, mappings, explicit exclusions, reconciliation keys and invalid-key policy, and expected column names and roles needed for reuse.
- **R15-FR-004** — Deduplication, normalization, and rules. Persist independent source and target deduplication settings, keys and ordering, remaining duplicate reconciliation key policy, global normalization defaults and column overrides, conversion policy, comparison rules, numeric and temporal tolerances, rounding, and null comparison.
- **R15-FR-005** — Acceptance and presentation preferences. Persist acceptance settings including dormant thresholds and the distinction between omitted thresholds and explicit zero under [Decision 64](open-decisions.md#decision-64--column-outcomes-and-configurable-acceptance). Persist default investigation and export preferences.
- **R15-FR-006** — Configuration-first workflow. Import before uploading datasets, apply applicable ingestion settings to the uploaded inputs, validate compatibility, and allow review and issue resolution before execution.
- **R15-FR-007** — Dataset-first workflow. Import against existing uploaded inputs. Validate compatibility and reparse only the affected original input when changed imported parsing settings are explicitly applied under R02. Support review and correction before execution.
- **R15-FR-008** — Compatibility statuses and validation stages. Validate imports against active datasets and supported application capabilities. Support `COMPATIBLE`, `COMPATIBLE_WITH_WARNINGS`, `INCOMPATIBLE`, `PENDING_VALIDATION`, and `INVALID_CONFIGURATION`. Use `PENDING_VALIDATION` when required datasets are unavailable or data-dependent checks remain incomplete. A known blocking dataset compatibility issue is `INCOMPATIBLE`. Use `COMPATIBLE` or `COMPATIBLE_WITH_WARNINGS` only after applicable checks succeed.
- **R15-FR-009** — Import review and editing. Preserve imported configuration in an editable working copy. Allow users to review, revise or reset settings and indicate unsaved changes.
- **R15-FR-010** — Version metadata and migration. Include configuration schema version and application version. Support configuration template version and relevant timestamps. Validate versions at import and support backward compatibility and migration where explicitly implemented.
- **R15-FR-011** — Draft files. Allow structurally valid drafts and dataset-incompatible configurations to be downloaded for later use. Prevent structurally invalid configurations from being exported as valid.

### Non-functional requirements

- **R15-NFR-001** — Declarative import security. Treat uploaded JSON as untrusted. Validate structure and allowed properties and values, enforce file size, nesting and structure limits, and provide actionable errors for malformed or unsupported content. Do not execute embedded code, SQL, commands or expressions, access user-supplied URLs or local paths, or accept credentials as reusable properties. Apply R17.

## Configuration and defaults

Configuration persistence uses JSON files. An import carries the selected settings and remains subject to the approved defaults and validation policies in the owning requirements. File and schema version handling follows R15-FR-010.

## Business rules

- **R15-BR-001** — Configuration data boundary. Saved files contain settings only. Exclude original and normalized records, results, profiling statistics, old execution IDs and metrics, dataset checksums, sensitive local paths, credentials, tokens, and unrelated session data. Saved files are separate from reports and execution results. The initial release uses portable JSON files without permanent server-side configuration storage, databases, or a shared library. Exclude upload handles, detected encoding/delimiter evidence, row lineage, and ingestion attempt or draft state from portable settings.
- **R15-BR-002** — Confirmed complete replacement. Require explicit confirmation before replacing an existing active configuration on import. Replace it as a whole upon confirmation. Automatic merging is outside the initial release.
- **R15-BR-003** — Missing required inputs. Block execution when mapped, reconciliation-key, deduplication-key, or ordering columns are missing. When an expected worksheet is missing, require the user to select a valid worksheet and revalidate.
- **R15-BR-004** — Schema compatibility. Apply the imported schema policy. Flexible may warn about additional columns without blocking. Strict blocks unresolved non-excluded differences. Treat column order as informational. Report inferred type differences and apply R05 and R09: configured conversion must succeed when required to resolve a Strict incompatibility.
- **R15-BR-005** — Dataset instance changes. Changed filenames or record counts alone do not cause incompatibility. Never silently change mappings, keys, normalization, or comparison policies to make an import pass.
- **R15-BR-006** — Execution eligibility. Block execution for unsupported modes, incompatible rules or unsupported versions that cannot be safely migrated. A draft with missing required settings cannot start preparation. No configuration may reach matching until applicable mandatory validation passes. Revalidate against current datasets before execution and never execute against parsed data that no longer corresponds to active ingestion settings. Pending data-dependent compatibility checks alone allow user-initiated preparation once preliminary validation passes. They cannot authorize matching or be presented as successful. Apply the R11 data-dependent gate before reconciliation matching.
- **R15-BR-007** — Configuration lifetime. Distinguish mutable active settings, saved reusable configuration, and the immutable effective execution snapshot. Changes to active settings do not modify existing results or snapshots. Allow reuse for a new execution, and preserve active settings across ordinary interactions and reruns within one session. Durable portability is through download and import. Browser refresh, closure, session expiration, and application restart can lose session state.

## Validation and error handling

Apply ingestion and worksheet checks from R01 and R02, mapping and rule compatibility from R04–R10, and execution validation from R11. Reject versions that cannot be safely migrated and surface compatibility issues before execution.

## Examples and edge cases

- A saved delimiter changes from comma to tab for the source. Applying the imported change explicitly reparses that original source and revalidates before reconciliation.
- A new filename with a different row count can still be compatible. A missing expected worksheet requires a valid user selection and revalidation.

## Resolved import compatibility

[Decisions 46–48](open-decisions.md#m-03-resolution) define unresolved expected worksheets, supported-format mismatches and dormant settings. Preserve the draft across retries. Require explicit user resolution of a different worksheet or format and affected-side revalidation. Portable files round-trip active and dormant settings, applying existing structural, version and security checks to both. Use portable configuration references and exclude session-specific internal identifiers.

## Acceptance criteria

- **R15-AC-001** — JSON round trip. Set source and target file and worksheet expectations, independent parsing, profiling and preview settings; configure mode, schema, mappings, exclusions, keys, duplicate and normalization settings, tolerances, rounding, null policy, acceptance and view/export preferences. Download, reimport, and verify all applicable settings and expected column roles survive. Edit and download a revised and a new file. Verify the newly supported applied parsing controls round-trip without persisting detected BOM/delimiter evidence, ingestion attempts or drafts. (R15-FR-001, R15-FR-002, R15-FR-003, R15-FR-004, R15-FR-005, R15-FR-009)
- **R15-AC-002** — Portable file contents. Inspect a saved JSON file after an execution and verify it excludes records, results, profiling data, execution IDs and metrics, file checksums, local paths, credentials and unrelated session data. Download and reuse it without relying on server-side storage. (R15-FR-001, R15-BR-001)
- **R15-AC-003** — Both import workflows. Import first, then upload compatible datasets and verify the imported ingestion settings, review and validation. Upload first, then change just one input’s parse settings by import. Verify that original input is reparsed and execution uses the new result only after validation. Verify upload or import alone does not start ingestion. Apply changed settings explicitly before verifying affected-side re-ingestion. Exercise the approved import compatibility paths in Decisions 46–48. (R15-FR-006, R15-FR-007, R15-BR-006)
- **R15-AC-004** — Compatibility and field gaps. Exercise the five compatibility statuses with valid settings, warning-level differences, incompatible inputs, pending dataset validation, and invalid configuration. Remove a mapped column, reconciliation-key column, deduplication-key column and ordering column in separate trials and verify a block. Remove the expected worksheet and verify valid user selection and revalidation are required. Check pending when datasets are absent and when conversion-dependent checks remain. Verify preparation is available after preliminary checks pass, known blockers give `INCOMPATIBLE`, and compatible statuses appear only after checks complete. (R15-FR-008, R15-BR-003, R15-BR-006, R11-BR-002)
- **R15-AC-005** — Schema policy and reuse. Use additional columns with Flexible and Strict, and exercise explicit exclusions under Strict. Verify order-only differences are informational. Change inferred types, report the change, and verify Strict resolves relevant incompatibility only after successful explicit conversion. Change filename and row count alone and verify no automatic block or settings rewrite. (R15-FR-008, R15-BR-004, R15-BR-005)
- **R15-AC-006** — Replacement and editing. Import while active settings exist. Decline confirmation and verify the prior settings remain. Confirm and verify complete replacement without merging. Review, edit, reset or revise the working copy and verify unsaved changes are indicated. (R15-FR-009, R15-BR-002)
- **R15-AC-007** — Version and unsupported settings. Round-trip the required version metadata and applicable template version and timestamps. Exercise a supported migration if implemented and an unsupported version with no safe migration. Verify incompatible rules or unsupported modes block execution and are not silently changed. (R15-FR-010, R15-BR-006)
- **R15-AC-008** — Draft and revalidation. Export a structurally valid incomplete or dataset-incompatible draft while execution is blocked. Import it in a new context and verify validation against current data. Verify structurally invalid content cannot be downloaded as a valid configuration. (R15-FR-011, R15-BR-006)
- **R15-AC-009** — Session and immutable snapshot. Run reconciliation, change active settings, and verify the execution result and configuration snapshot remain unchanged. Verify the active edits survive ordinary interactions and reruns in the same session and can be reused for a new execution or saved for later import. (R15-BR-007)
- **R15-AC-010** — Untrusted configurations. Use inert security validation fixtures for malformed JSON, unsupported properties and values, embedded credentials, executable-looking content, paths, and remote URLs, alongside fixtures breaching configured size or nesting limits. Verify actionable rejection and that no executable action or path or network access occurs. (R15-NFR-001)

## Dependencies

[R01](R01-data-source-selection.md) and [R02](R02-data-ingestion-and-parsing.md) for input and parsing, [R03](R03-data-preview-and-profiling.md) for preview and profiling, [R04](R04-comparison-modes.md), [R05](R05-schema-comparison.md), [R06](R06-column-mapping.md), [R07](R07-key-selection-and-validation.md), [R08](R08-duplicate-handling.md), [R09](R09-data-normalization.md), and [R10](R10-comparison-rules-and-tolerances.md) for comparison configuration, [R11](R11-reconciliation-engine.md) and [R12](R12-results-dashboard.md) for snapshots and acceptance, [R13](R13-detailed-mismatch-analysis.md) and [R14](R14-report-generation-and-export.md) for default result preferences, and [R16](R16-performance-and-scalability.md), [R17](R17-security-and-data-privacy.md), and [R18](R18-ui-ux-design.md) for resource limits, security, and workflow.

## Future enhancements

Hybrid file-based and permanent configuration management, user-specific saved configurations, permanent and shared libraries, version history, selective import and merging, template inheritance, parameterized configurations, scheduling, and CLI and API-based execution.

## Open technical decisions

Define the JSON schema, version numbering, migration strategy, and which versions are supported. Specify template-version and timestamp representation, safe ingest size and structural limits, and status mapping when different input formats or unavailable expected settings require user review.
