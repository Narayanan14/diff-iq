# R17 — Security and Data Privacy

## Approval status

Approved. Implementation is Not Started. Verification is Not Tested.

## Objective

Protect uploaded datasets, reconciliation configurations, and generated results throughout processing and export.

## Scope

Public unauthenticated and local execution, session-scoped data handling, input and export security, operational logging, and privacy communication.

## Functional requirements

- **R17-FR-001** — Access modes. Support public access without mandatory authentication and local execution. Authentication, access-controlled private deployments and user-specific workspaces are deferred.
- **R17-FR-002** — Privacy communication. Show a concise notice before dataset upload and provide a security and privacy page or section. Explain server-side processing in hosted deployments and local processing in trusted environments, risks for confidential or regulated data, session scope and clearing, and sensitive export risks.
- **R17-FR-003** — Upload validation. Check applicable extension, actual format, size, emptiness, corruption, supported type, dataset dimensions, filename safety, and decoding. Give actionable messages without exposing internal details. Validate supported text candidates without treating absent BOM or expected Unicode zero bytes alone as proof of binary content. Apply strict R02 decoding and explicit BOM conflict handling. Under Decision 40 reject decoded NUL without removing or replacing it. Preserve already admitted originals for authorized retry and retain binary-content safeguards.
- **R17-FR-004** — Safe workbook handling. Apply compressed-entry and expanded-size limits on untrusted Excel workbooks. Protect against excessive expansion. Never execute formulas, macros, external connections, embedded objects or scripts, and never follow external workbook links. Bound selected worksheet decoding and applicable supporting-part processing. Keep formula interpretation passive and reject unsupported required representations without following external references.
- **R17-FR-005** — Formula cache handling. Use cached values by default and allow explicit formula-text ingestion under R02. Apply the R02 cached-value ingestion blocker for missing in-scope caches and report them separately from ordinary nulls and legitimately empty calculated results. Preserve originals and give actionable recovery guidance. Communicate that cached values may be stale.
- **R17-FR-006** — Safe Excel and CSV exports. Write untrusted Excel text as data. Protect spreadsheet consumers against formula injection while preserving legitimate representations where safe. Do not generate macros or external data connections. Default to spreadsheet-safe CSV; allow raw CSV only by explicit choice with a warning about spreadsheet formula execution. Preserve traceability and document safety-related representation changes.
- **R17-FR-007** — Safe HTML, PDF and JSON exports. Escape untrusted dataset values, filenames, worksheet names, headers and configuration values in HTML. Use trusted embedded scripts and require no external scripts, tracking, or network calls for offline viewing. Render untrusted content as safe text in PDF and generate valid structured JSON without executable content.
- **R17-FR-008** — Configuration validation. Treat imported configuration as declarative JSON. Validate supported structure, allowed properties and values, size and nesting limits. Reject executable content and credentials. Do not evaluate arbitrary expressions, run SQL or shell commands, or access arbitrary paths or URLs. Apply R15 compatibility rules.
- **R17-FR-009** — Session expiration and clearing. Support session cleanup after confirmed explicit clearing, input replacement, processing failures, unused temporary resources, expiration and abandoned sessions. Where feasible, warn of impending expiration. Browser closure alone must not be the only cleanup trigger.
- **R17-FR-010** — Operational diagnostics. Provide actionable user-facing diagnostics without exposing raw internal stack traces to public users. Sanitize error handling to prevent accidental disclosure of sensitive data.

### Non-functional requirements

- **R17-NFR-001** — Hosted transport. Use HTTPS in hosted deployments.
- **R17-NFR-002** — Session isolation. Use appropriately random session identifiers and session-scoped temporary storage. Isolate datasets, configurations, results, and reports. Prevent cross-session access and predictable download identifiers. Shared application caches may contain non-sensitive static resources where appropriate and must exclude sensitive user data.
- **R17-NFR-003** — Resource abuse controls. Apply R16 limits to oversized inputs, excessive dimensions and archive expansion, repeat requests, concurrent workloads, report generation and long-running jobs. Apply appropriate throttling and configurable concurrency controls to bound each session’s consumption.
- **R17-NFR-004** — Secure development. Require dependency vulnerability and secret scanning, appropriate version management, synthetic development and test data, appropriate ignore rules for temporary resources, local secrets and artifacts, and security review before release. Exclude hardcoded credentials, real confidential datasets and sensitive generated reports from the public repository.

## Configuration and defaults

Public and local operation are supported. Cached Excel formula values and spreadsheet-safe CSV are defaults. A configurable 30-minute inactivity timeout is proposed and awaits hosting lifecycle validation.

## Business rules

- **R17-BR-001** — Session-scoped lifecycle. No permanent application storage for uploads, parsed or normalized data, profiles, reconciliation results, user configurations or reports. Use temporary session-scoped files when needed. Downloaded files are user-managed copies. Clearing or expiring an application session cannot delete those copies, and expired data has no permanent application recovery path.
- **R17-BR-002** — Accurate privacy claims. Explain actual and verified hosting behavior. Hosted execution processes uploaded data on the server. Recommend trusted local use for sensitive datasets. Do not present public hosting as providing enterprise-grade access control. Hosting-provider retention and infrastructure security claims require verification. Do not claim GDPR, HIPAA, SOC 2 or other compliance or certification without appropriate verification. Do not claim forensic deletion or guaranteed physical erasure.
- **R17-BR-003** — Upload containment. Validate file content in addition to extension. Sanitize filenames for temporary storage and reports, prevent arbitrary access and path traversal, and reject executable, macro-enabled or password-protected unsupported formats.
- **R17-BR-004** — Sensitive logging controls. Operational logs may include non-sensitive execution ID, app version, processing stage, duration, status, counts, resources and sanitized error categories. By default exclude original and normalized values, keys, mismatch values, complete configurations, credentials, tokens, sensitive paths, filenames and column names.
- **R17-BR-005** — External service independence. Initial release requires no external LLM, processing API, database, file storage, analytics or error reporting service. Do not transmit dataset content to unrelated services. Future AI capabilities must address consent, minimization, masking and outbound data.
- **R17-BR-006** — Protect active operations. Inactivity alone cannot expire an active reconciliation or report generation. Coordinate R16 cleanup to preserve resources needed by those operations. Reject explicit clearing requests during reconciliation or export generation under R16. The restriction preserves timeout and abandoned-session cleanup and requires no cancellation capability.
- **R17-BR-007** — Authoritative export integrity. Safety-related output representations leave authoritative outcomes unchanged and preserve mandatory traceability under R14.

## Validation and error handling

Validate untrusted inputs before processing. Match user-facing explanations to the actual deployment and include useful corrective actions without exposing internal paths, stack traces, or sensitive contents.

## Examples and edge cases

- A file with an Excel extension and incompatible contents fails format validation. A missing formula cache in a supported workbook is flagged and kept distinct from an ordinary null.
- Clearing a session releases eligible application resources. An already downloaded report remains the user’s copy.

## Acceptance criteria

- **R17-AC-001** — Access, HTTPS and notice. Verify public workflow can be used without mandatory authentication and local execution is supported. In a hosted deployment, verify HTTPS, a pre-upload notice and security/privacy guidance describing server-side processing, trusted local use for sensitive datasets, session scope, clearing and exported data. Check claims against the verified deployment and review any compliance or deletion claims for substantiation. (R17-FR-001, R17-FR-002, R17-NFR-001, R17-BR-002)
- **R17-AC-002** — Upload validation and containment. Use defensive fixtures for an extension/content mismatch, empty and corrupt files, unsupported macro-enabled and password-protected workbooks, oversized dimensions, unsafe names and decoding errors. Verify appropriate rejection, sanitized file handling, blocked arbitrary path access and actionable diagnostics without raw internals. Exercise supported BOM-less Unicode and unsupported binary inputs independently and verify both the selection and strict byte validation boundaries. Check that decoded NUL is blocked with safe original location where reliable and that ordinary wide-encoding zero bytes remain valid. (R17-FR-003, R17-BR-003, R17-FR-010)
- **R17-AC-003** — Workbook isolation and formula caches. Use workbook fixtures with inert indicators for formulas, macros, external connections and embedded objects. Verify passive ingestion with no execution or external link following, default cached values, explicit text mode and the scoped missing-cache blocker with diagnostics distinct from genuine or legitimately calculated emptiness. Verify explicit formula-text mode handles cacheless formulas without executing them. Verify stale-value guidance and rejection at configured archive expansion limits. Exercise supported and unsupported special formulas, indeterminate cache evidence, and native versus cached Excel errors under the configured error policy. (R17-FR-004, R17-FR-005, R17-NFR-003)
- **R17-AC-004** — Safe spreadsheet exports. Use harmless formula-like text and leading-zero identifiers. Verify Excel exports these safely, CSV escapes by default, raw CSV requires explicit selection and warns, and representation changes are documented without changing execution outcomes or traceability. (R17-FR-006, R17-BR-007)
- **R17-AC-005** — Safe offline and structured exports. Use inert markup-like data in values, filenames, headers, worksheets and configuration. Verify HTML renders content as text and functions offline without external calls, PDF safely renders text, JSON is valid structured data, and output keeps authoritative values traceable. (R17-FR-007, R17-BR-007)
- **R17-AC-006** — Declarative configuration import. Exercise malformed, oversized or over-nested JSON and unsupported configuration content, including inert path, URL, command and credential fixtures. Verify validation and rejection without execution or external access. (R17-FR-008)
- **R17-AC-007** — Isolation and busy capacity. Use independent sessions and verify each session can access only its own datasets, configurations, results and reports. Verify session IDs and download references are unpredictable, temporary storage is scoped, sensitive caching is isolated and repeated, concurrent or expensive requests respect configured capacity. (R17-NFR-002, R17-NFR-003)
- **R17-AC-008** — Logs, diagnostics and external services. Run successful and failing operations with distinct synthetic sentinel data. Verify permitted aggregate operational metadata, exclusion of sensitive fields, sanitized diagnostics and absence of raw stacks. Verify normal use does not require external services and uploaded data is not transmitted to unrelated services. (R17-FR-010, R17-BR-004, R17-BR-005)
- **R17-AC-009** — Session cleanup and active operations. Exercise confirmed clearing, replacement, failure, temporary resource release, expiry and abandonment. Verify resources are cleaned without relying on browser closure, and idle time cannot expire an active run or report. Confirm warning where feasible, no persistent recovery, and retention of already downloaded files. Verify an explicit clear request during either active operation leaves required resources intact and that expired and abandoned sessions still follow their eligible cleanup paths. (R17-FR-009, R17-BR-001, R17-BR-006)
- **R17-AC-010** — Release security evidence. Review scanning results, dependency management, repository contents, data provenance, ignore rules, and security review evidence. Verify no embedded credentials, real confidential data or sensitive reports are committed and fixtures are synthetic. (R17-NFR-004)

Comprehensive verification follows R18 and R16 under [Decision 68](open-decisions.md#decision-68--remaining-release-sequence). Include the R14 functional export controls in the security evidence. Under R17-AC-004 and R17-AC-005, inspect spreadsheet and document encodings, safe archive entries and filenames, strict JSON and offline HTML. Under R17-AC-007 and R17-AC-009, exercise cross-session denial and artifact access after replacement, clear, eviction, failed writes and abandonment. [Export verification and lifecycle](../architecture/export-architecture.md#design-readiness)

## Dependencies

[R01](R01-data-source-selection.md) and [R02](R02-data-ingestion-and-parsing.md) for upload and formula behavior, [R14](R14-report-generation-and-export.md) for report protections and traceability, [R15](R15-configuration-persistence.md) for declarative imports, [R16](R16-performance-and-scalability.md) for resource and session controls, and [R18](R18-ui-ux-design.md) for privacy and status communication.

## Future enhancements

Authentication, RBAC, SSO, private organizational workspaces, permanent security audit logs, persistent-storage encryption at rest, data masking, data loss prevention, organization-specific retention, and compliance-oriented deployment controls.

## Open technical decisions

Validate session expiry and abandonment signals, cleanup scheduling and hosting behavior, the proposed inactivity default and warning, archive and configuration limits, and throttling policies with R15 and R16. Reliable detection of missing formula caches remains open under R02.
