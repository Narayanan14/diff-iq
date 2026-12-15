# Security and privacy design

DiffIQ accepts untrusted data in a single Python process. Public hosted use is unauthenticated and requires HTTPS. Local use moves processing to the user's trusted machine. In either environment, application services authorize resource access, the resource manager controls admission and lifetime, and adapters handle parsing and rendering. Core reconciliation consumes source-independent data. [R17 security and privacy](../requirements/R17-security-and-data-privacy.md) · [System boundaries](system-architecture.md#system-context-and-release-boundary)

## Threat model and trust boundaries

| Boundary and assets | Threat | Control and owner | Residual risk to verify |
| --- | --- | --- | --- |
| Browser to hosted server, uploads, session and downloads | Interception, spoofed requests, cross-session retrieval | Hosted HTTPS and session-bound operations. The application checks ownership on every read, mutation and download. Use unpredictable session and download references. | TLS, browser connection handling, request isolation and hosting configuration require verification. Public users can still choose to upload sensitive content. |
| Upload to parser, host CPU, memory and file system | Corrupt or unsupported files, excessive resource demand, embedded workbook content | Validate and reserve resources before parsing. Adapters read supported content as data with archive and dimension limits. Use application-owned paths and passive workbook handling. | Parser defects, inaccurate estimates and host limits may still interrupt processing. |
| Configuration import to application | Unsupported or hostile expressions, arbitrary file or network access, secrets in settings | Bound JSON before use. Accept declarative versioned settings and validate structure and compatibility. Reject executable and credential-bearing content. | Schema and migrations must maintain the same boundary. Provider and dependency behavior need validation. |
| Session resources, latest result and temporary files | Cross-session exposure, stale reference reuse, cleanup race | Authorize by session and resource identity. Pin evidence during operations. Coordinate admission, publication, clearing and release at the application boundary. | Verify concurrent use, reruns, disconnects and process restarts. |
| Export generation to downloaded report | Spreadsheet or browser interprets untrusted values, incomplete or unauthorized download | Context-aware format encoders, complete artifact publication, session-bound access and privacy warning. | Downloaded copies leave application control. Raw CSV and downstream tools retain user-managed risk. |
| Dependency and runtime boundary | Vulnerable libraries, secret exposure or sensitive telemetry | Locked dependencies, dependency and secret scanning, synthetic test data and bounded operational logging. Validate effective host settings and data egress. | Scanners provide partial coverage. A compromised runtime or provider is beyond the session isolation guarantee. |

Public access does not convey access to another session. Session isolation is a logical application boundary within a shared process. Trusted local execution still treats files, configuration and embedded content as untrusted. [R17-FR-001–002 and R17-NFR-001–004](../requirements/R17-security-and-data-privacy.md)

## Upload and ingestion

1. Check the supported format selection and filename extension. Reserve capacity using the per-file and combined byte limits before expensive work. Apply a bounded read when size is unknown, and check actual bytes and applicable stage budgets.
2. Use an application-controlled temporary name and a session-owned directory or resource handle. Treat the original filename as metadata for authorized display and export. Sanitize rendered and download names and keep user-supplied paths out of file resolution.
3. Verify actual content against the expected format. Reject corrupt, malformed, encrypted or password-protected unsupported files, unsupported macro-enabled or executable formats, and unsupported encodings or decoding failures. Report the affected side and safe correction guidance. Apply R02’s malformed-record blocker without partial ingestion.
4. For Excel, validate compressed entry and expansion budgets before workbook parsing. Enforce actual expanded-size bounds while reading. Avoid arbitrary archive extraction. Ignore active workbook content and prevent evaluation or activation of formulas, macros, scripts, embedded objects and connections. Never follow external workbook links. Read cached formula values by default with a staleness notice, or retain formula text in the explicitly selected mode. Reliable cache-missing evidence stays distinct from nulls.
5. While parsing, enforce dataset row, column and cell limits and combined workload limits. Publish a fully validated dataset version through dataset management. Release unowned partial resources on error and preserve required originals for permitted retry.

[Decision 26](../requirements/open-decisions.md#m-02-resolution) resolves the M-02 product gate. Cached-value mode blocks on an in-scope missing cache and preserves the original for retry. Formula-text mode stays explicit and passive. Archive limits and cache detection require validation. [R01 source selection](../requirements/R01-data-source-selection.md) · [R02 parsing](../requirements/R02-data-ingestion-and-parsing.md) · [Ingestion adapter contract](ingestion-and-adapter-design.md#adapter-interface-and-flow) · [Resource admission](performance-and-scalability-design.md#resource-admission-and-lifecycle)

## Configuration import

Validate byte and nesting limits, JSON structure, supported schema version or implemented migration, and allowlisted fields and values before import. Apply structural checks to migrated values and semantic and compatibility checks against current inputs. Keep validated settings declarative. Reject executable expressions, arbitrary SQL, shell commands, code and credentials. Resolve dataset selections from session-owned inputs. Configuration cannot choose arbitrary filesystem paths or network destinations. Report safe field references and reasons and exclude sensitive payloads and raw exceptions from messages. [Decisions 46–48](../requirements/open-decisions.md#m-03-resolution) resolve M-03. Apply structural, version and security checks to dormant settings as well as active settings. [R15-NFR-001 and R15-AC-010](../requirements/R15-configuration-persistence.md) · [Serialization and validation](configuration-design.md#serialization-and-validation-layers)

## Session isolation and resource ownership

Uploads, parsed data, active configurations, results and artifacts belong to the owning session. Only non-sensitive static data is eligible for a shared cache. Admission may share aggregate resource accounting. Check session, requested result and dataset version associations before resolving original values. Never use a user-controlled path, filename, or replacement dataset as a lookup fallback. Restrict temporary resources to authorized owners and keep them outside any general public file path.

M-04 retains only the latest successful result subject to capacity. Stale results retain their original evidence. Atomically withdraw access to the complete result before eviction and notify the user. In-flight export and reconciliation owners keep required evidence until safe release. Reconcile candidate publication, result replacement, expiry and cleanup through the same ownership checks. Release resources from failed work once no authorized owner needs them.

M-06 disables explicit clearing in the UI and rejects it at the application boundary while reconciliation or export generation is active. Preserve confirmation when clearing becomes available. Recheck active ownership at confirmation, coordinated with admission. Inactivity alone cannot expire active work. Independently validate timeout handling, abandoned-session detection and expiry cleanup beyond browser closure. Cleanup scheduling, the proposed inactivity duration, warning feasibility and cancellation remain unverified. [Session design](session-and-state-management.md#lifecycle-and-cleanup) · [Approved clearing behavior](session-and-state-management.md#active-operation-clearing--m-06)

R14 provides initial functional controls. R17 verifies the complete R18 experience and the full export path, including typed and context-aware output encoding, safe filenames and ZIP entries, owner-checked download and revocation, resource rejection, privacy and cleanup. [Export conditions](export-architecture.md#resource-and-delivery-conditions)

## Export and download controls

The report delivery component sends authorized bytes in the owning Streamlit session and uses a transient browser blob for the download. The server exposes no report media route. Apply the artifact and delivery budgets before binding this component to a writer. Format writers still own spreadsheet safety, HTML escaping, strict JSON, ZIP validation and document-specific integrity. [Common foundation](export-architecture.md#common-export-foundation)

| Format or stage | Control |
| --- | --- |
| Excel | Write untrusted text as data and preserve supported typed values. Disable automatic interpretation of untrusted values as formulas or links. Generate passive workbooks without macros or connections. |
| CSV | Default to spreadsheet-safe escaping and disclose any safety-related representation change. Allow raw CSV only after explicit opt-in with a warning about spreadsheet execution. Apply safe names to category files and ZIP members. |
| Standalone HTML | Escape user-derived content in the output context, including attributes and embedded chart data. Keep scripts and assets trusted and embedded. Treat headers, filenames and values as data. The report requires no external dependencies, tracking or network calls. |
| JSON | Serialize declarative values with a structured encoder. Preserve explicit DEFINED, UNDEFINED and NOT_APPLICABLE for selected metrics and exclude credentials, paths and unrelated data. |
| PDF | Render untrusted values as text. Keep user-supplied markup, actions and external content out of the report representation. |
| Artifact access | Store staged artifacts within the owning session. Publish complete outputs only after resource and traceability checks. Authorize access and hold active references until safe release. Release failed generation artifacts and unused resources; downloaded copies remain under the user's control. |

Export protections transform only the output representation. The authoritative result, original values, metrics, verdict and required provenance stay intact. [R14 export](../requirements/R14-report-generation-and-export.md) · [Export adapter contract](export-architecture.md#orchestration-and-adapter-contract) · [Explicit metric states](export-architecture.md#undefined-metrics-and-l-02)

## Logging and privacy communication

Use structured stage and outcome events with a non-sensitive execution identifier for correlation. Allow timestamps, duration, status, safe reason codes, counts and aggregate resource measurements. Exclude raw records and values, reconciliation keys, sensitive configuration, credentials, tokens, original filenames, column names and sensitive paths by default. Whitelist fields instead of forwarding exception objects. Send actionable sanitized diagnostics to the owning session. Correlation identifiers do not grant access to results.

Show the pre-upload privacy notice and the detailed privacy guidance. Explain server-side processing in public hosting, options for trusted local processing, the sensitivity of uploaded and downloaded files, and session clearing and expiry. Recommend trusted local use for confidential or regulated data. Describe only verified hosting behavior. Avoid claims of regulatory compliance or guaranteed secure deletion.

Use synthetic test fixtures for all shared development and validation. Audit locked dependencies and scan repository changes for secrets. The application requires no external analytics, LLM services or external data storage. Check effective provider and dependency behavior before publishing privacy assurances. [R17 logging and privacy rules](../requirements/R17-security-and-data-privacy.md#business-rules) · [Operational readiness](deployment-architecture.md#operational-readiness)

## Control verification matrix

These checks define future verification and evidence to capture. Application and hosted checks require an implemented candidate and synthetic data.

| Control | Verification approach | Traceability |
| --- | --- | --- |
| Secure transport and notice | Inspect hosted HTTPS and the pre-upload and download notices. Exercise local operation with no hosted services. | R17-AC-001, R18-AC-012 |
| Input validation | Use synthetic invalid format, encoding and dimension fixtures. Verify explicit rejection without partial publication or unsafe file access. | R01-AC-007, R02-AC-015, R17-AC-002 |
| Workbook isolation and expansion | Verify archive limits and passive handling of workbook content. Check default cached-value behavior and explicit formula text. Verify the cached-value blocker, genuine blanks, legitimately empty calculated values, available caches and passive formula text under R02. | R02-AC-011, R17-AC-003 |
| Config validation | Use inert unsupported settings and boundary-size or nesting fixtures. Check sanitized errors and confirm no external I/O or execution. | R15-AC-010, R17-AC-006 |
| Output safety and provenance | Inspect workbook cell types and CSV defaults and raw opt-in. Inspect offline HTML without external access, safe PDF text, and parsed JSON with explicit states. Compare outputs to retained original evidence and authoritative scope. | R14-AC-009, R14-AC-011, R14-AC-012, R17-AC-004, R17-AC-005 |
| Isolation and lifecycle | Run two synthetic sessions. Check denied cross-session access and owner-scoped temporary resources. Interleave admission, clear, failure, eviction, publication and export. Check automated expiry and abandonment independently. | R16-AC-006–008, R17-AC-007, R17-AC-009 |
| Diagnostics and release evidence | Review sanitized stage logs under success and failure, dependency and secret scans, data provenance, and effective host behavior. Verify no dataset content leaves the application boundary for unrelated services. | R17-AC-008, R17-AC-010 |

## R02 upload and parser boundaries

Bound actual archive and supporting-part consumption and parser work, since declared worksheet dimensions and compressed bytes do not establish safety. Preserve passive interpretation and keep in-scope cache ambiguity, Excel errors and unsupported formulas explicit. Qualify the R01 selection gate for supported BOM-less Unicode without accepting unsupported binary files. Use strict decoding without fallback. User diagnostics can use authorized worksheet/cell and reliable logical record or physical spans. Keep sensitive values out of operational logs.
