# Session and state management

Application services own workflow transitions within the layered modular monolith. The Streamlit boundary binds views and user commands to a centralized logical `SessionContext`. Core stages receive pinned execution inputs and settings and have no Streamlit dependency. The resource manager and session storage adapter manage backing resources. [System architecture](system-architecture.md#source-code-dependency-direction)

## Session context and ownership

| State or reference | Logical owner |
| --- | --- |
| Session identifier, generation and activity | Session manager. Use appropriately random identifiers scoped to each session. Track activity and whether the session admits work. A generation or equivalent ownership guard rejects late commands or publication after invalidation. |
| Active source and target references, parsed datasets, schema and profiles | Dataset management owns the active slots and parsed versions. Core schema analysis owns inferred-type evidence. Detailed profiles are optional and version-bound. |
| Active configuration and compatibility | Configuration service holds the active revision and import candidate. Validation service binds preliminary and preparation evidence to the assessed settings and datasets. |
| Deduplication preview | Validation service stores tagged preview evidence and invalidates it when applicable dependencies change. |
| Workflow and navigation | Application tracks readiness and workflow phase. Streamlit renders them and maintains widget state and selected view without owning domain transitions. |
| Active execution and progress | Reconciliation service holds the admitted attempt, immutable execution snapshot and input versions, actual stage, elapsed time and terminal execution metadata. |
| Latest successful result and freshness | Session result slot owns at most one accessible completed result and its full lineage. Track freshness relative to active inputs and the execution-affecting settings revision. |
| Investigation view | Result-query state holds search, filters, ordering and page state for the selected result. |
| Export operation | Export orchestration holds operation ID and status, result and scope snapshot, active resource references, warnings and download availability. |
| Temporary resources | Session/resource management tracks uploads, parsed and working resources, and reports with their owners and access scope. Concrete adapters manage release. |

Sensitive uploads, datasets, configurations, results, and reports are session-scoped. Shared capacity accounting can track limits and usage without carrying user data. Sensitive data stays out of shared caches. Avoid relying on browser closure or Streamlit state alone to detect abandonment. [R16](../requirements/R16-performance-and-scalability.md) · [R17-NFR-002](../requirements/R17-security-and-data-privacy.md#non-functional-requirements)

## Independent state dimensions

| Dimension | Meaning |
| --- | --- |
| Workflow | Empty, collecting or ready datasets, configuring, reviewing validation, active execution, completed attempt or failed attempt. Navigation may revisit setup or retained results independently. |
| Execution status | The active or most recent attempt’s stage and terminal `SUCCESS`, `SUCCESS_WITH_WARNINGS`, `VALIDATION_FAILED`, `FAILED`, or `CANCELLED` if supported. Preliminary rejection can leave initiation blocked without a run. |
| Validation status | Independent check and compatibility state, including known blockers, warnings and pending data-dependent checks. |
| Result freshness | No available result, current, or stale relative to active setup. Stale is a freshness indication on an otherwise complete successful result. |
| Acceptance verdict | `PASS`, `FAIL`, or `NOT_EVALUATED` from the selected result. |
| Export status | Separate requested, generating, ready or failed operation state, with authorized artifact access when ready. |

A new failed attempt changes the latest attempt status. A retained successful result still has its own original execution status and verdict. A workflow with incomplete current settings can expose a stale completed result independently.

```mermaid
flowchart LR
  A[Empty] --> B[Collect datasets]
  B --> C[Configure]
  C --> D[Review and validate]
  D -->|Known blocker| C
  D -->|Explicit run and preliminary checks pass| E[Execute preparation and reconciliation]
  E -->|Complete| F[Completed attempt]
  E -->|Validation or runtime failure| G[Failed attempt]
  F --> C
  G --> C
```

## Streamlit reruns and application integration

A rerun reads the current session projection and handles explicit user commands. Display changes, paging, filters, export preferences and revisiting a page perform queries or state edits only. An explicit Run command checks session and input revisions, preliminary validation, and capacity. Claim the session's active execution slot before starting work. A repeated delivery or second click cannot claim the same slot while active. Validate the concurrency and command handling mechanism on supported runtimes.

Guard both the UI and the application command boundary against execution-affecting edits during an admitted run. The running core sees immutable input references and settings. Report actual stage and elapsed time and expose terminal diagnostics before releasing admission. Export is an explicit separate command and consumes its own pinned, completed result. [R11 processing pipeline](reconciliation-engine-design.md#processing-pipeline) · [R18-FR-005–009](../requirements/R18-ui-ux-design.md#functional-requirements)

```mermaid
sequenceDiagram
  participant UI as Streamlit presentation
  participant DS as Dataset and configuration services
  participant VS as Validation service
  participant RS as Reconciliation service
  participant SM as Session and resource managers
  participant QS as Result query service
  participant ES as Export service
  UI->>DS: Change input or settings
  DS->>VS: Invalidate and validate changed evidence
  DS->>SM: Update active versions and result freshness
  UI->>RS: Explicit run
  RS->>VS: Check known preliminary blockers
  RS->>SM: Claim run and pin inputs and settings
  RS->>VS: Confirm checks apply to the pinned attempt
  RS->>RS: Invoke core preparation and pipeline
  RS->>SM: Publish complete result or record attempt failure
  UI->>QS: Read selected completed result
  UI->>ES: Explicit export for selected result
  ES->>SM: Acquire result resources
  ES->>QS: Read full requested scope
  ES->>SM: Publish artifact or release failed work
```

Services invoke the same core validation, reconciliation and query semantics through their existing boundaries. The app entry point composes adapter dependencies. [Package dependency rules](project-structure.md#dependency-rules)

### Export artifact ownership

The export service is owned by the comparison session. It stages a bounded bundle in memory and publishes under the same lock that controls retained-result ownership. Replacing or evicting a result removes the associated download access and invalidates candidate publication. The session component authorizes delivery on each request. After explicit clear the application drops its references. Runtime expiry reclaims the session through Streamlit's disconnected-session storage lifecycle. [Common foundation](export-architecture.md#common-export-foundation)

Reserve a separate one-per-session generation slot and retain the latest successful bundle only. Associate staged candidates and downloads with the session and pinned result. Recheck result authorization at publication and download. Revoke artifact access on result replacement, clearing and eviction before releasing leased resources. Coordinate both UI and application clear guards with the active slot. A failed generation preserves the reconciliation result and the prior bundle where capacity permits. [Export lifecycle](export-architecture.md#orchestration-and-adapter-contract)

## Latest-result retention

M-04 Option B is approved. Retain only the latest successfully completed result within the active session, subject to capacity. Keep the execution snapshot and complete investigation and export evidence bound to that result. [Decision 21](../requirements/open-decisions.md#resolved-decisions) · [Result provenance](result-and-metrics-design.md#result-provenance-and-retention)

| Event | Slot and freshness behavior |
| --- | --- |
| Replace or reparse either dataset | Retain the latest result as stale. Retire the former active input reference while keeping the retained result’s version-bound evidence available. |
| Change execution-affecting configuration | Retain the latest result as stale and revalidate the current setup. |
| Change filters, sorting, pagination or export preferences | Keep the result and its freshness. Export and query operate on the selected result ID. |
| Publish a complete successful execution | Replace the previous result, including a success with an acceptance `FAIL` verdict. Set freshness from the published input versions and settings relative to the active setup. |
| New execution fails | Keep the earlier result and its freshness if capacity permits. Failure appears in the new attempt state only. |
| Resource pressure | Evict the previous result when required and notify the user that its investigation and export are unavailable. Revoke access to the whole result before releasing required evidence. |
| Explicit session clearing | Remove the result when clearing proceeds. Disable explicit clearing during active reconciliation or export generation under decision 22. |
| Session expiry | Remove the result and clean unused session resources. Inactivity alone cannot expire protected active work. |

At initiation, acquire input-version references for the execution. When a candidate completes, verify the session is still valid for publication and that the attempt owns the active slot. Check complete result evidence and acquire its dependencies before making it visible. Transfer ownership from the attempt to the result slot and swap the pointer as one logical operation. On failure, release candidate resources and keep the previous slot unless a separate capacity eviction was necessary. A result ID superseded or evicted during request admission becomes unavailable, never an alias for the new result.

Authorize reads and export admission against the session and selected slot and acquire backing references as part of admission. Release the old slot’s ownership after replacement or eviction. An already admitted read or export can hold only the references it needs until safe release. This temporary ownership creates no result history or new access to the former slot. If evidence is unavailable, fail explicitly and prevent a partial result from appearing complete. Resolve each lookup against result-owned input versions only. [R11 result integrity](../requirements/R11-reconciliation-engine.md#business-rules) · [R16 active protection](../requirements/R16-performance-and-scalability.md#business-rules)

## Lifecycle and cleanup

| Phase | Behavior |
| --- | --- |
| Initialize and interact | Create empty session-scoped state and track activity. Apply user commands and preserve valid state across normal reruns. |
| Start a new workflow or replace inputs | Preserve the approved reset confirmation and configuration reuse options. Apply invalidation and retention rules and release resources that no active slot, result or operation owns. |
| Execute and finish | Admit one reconciliation per session, pin inputs and settings, and monitor actual stages. Release the attempt claim on completion or failure. Clean partially prepared resources on failure. |
| Generate export | Acquire result evidence and export-specific resources. Publish a complete artifact or return an actionable failure. Keep the artifact scoped to the session and release unused work once safe. |
| Clear and expire | On permitted clearing or expiry, retire session access, remove the retained slot and release eligible resources. Track in-flight owners and fence publication from an invalidated session. |
| Abandonment | Evaluate an application-level cleanup mechanism that observes activity, active operations and session expiry. Validate expiry detection, warnings where feasible, and recovery after interrupted cleanup. |

Reference tracking, leases, or result-owned columnar evidence are candidate implementations. Validate atomic ownership handoff, idempotent cleanup, active-operation protection, memory limits and meaningful eviction notification. The proposed inactivity timeout and hosting-specific cleanup mechanisms require validation. The application retains data only within the session, and downloaded files are user-managed copies. [R17 open technical decisions](../requirements/R17-security-and-data-privacy.md#open-technical-decisions)

## Active-operation clearing — M-06

**Option A is approved in decision 22.** Disable explicit clearing during active reconciliation or export generation. Explain the active operation in the UI and restore the confirmed clear action after all active operations complete, fail or safely terminate.

At the application or session boundary, serialize clear confirmation with operation admission. Recheck the active state at confirmation. If an operation owns resources, reject the clear request without changing session state or releasing references. On accepted clearing, fence late publication and prevent new admissions before releasing eligible resources. Preserve session expiry, abandoned-session cleanup, timeout behavior and active resource protection independently of the explicit clear action.

Cooperative cancellation remains optional and requires feasibility and safety validation. Verify concurrent admission and clearing, terminal release, reruns, and expiry and abandonment independently. Cleanup timing depends on the validated runtime. [R16](../requirements/R16-performance-and-scalability.md#functional-requirements) · [R17](../requirements/R17-security-and-data-privacy.md#business-rules) · [Audit findings](README.md#deferred-audit-findings)

## Explicit ingestion and version fencing

Decision 35 separates selection, draft, applied configuration, attempt and published version per side. Upload and ordinary reruns issue no ingestion request. Ingest Data starts an initial parse. Apply & Re-ingest pins the changed revision and old owned resources as needed, invalidates affected dependents, marks any retained result stale, and admits just the affected original. A draft can be discarded and blocks reconciliation while pending without replacing the published dataset or stale-marking its result. Prevent duplicate active requests, fence operation completion on session/selection/worksheet and applied identity, and release candidate resources on failure or supersession. An older dataset may remain owned by a retained result but is unavailable for a new run after relevant invalidation or failed applied ingestion. Do not change the opposite side.

## R11 application implementation

The Streamlit **Reconciliation** tab explicitly admits a run through [ComparisonSetup](../../src/diffiq/services/comparison_setup.py). The service shares the selection lock for admission, editing guards, result handoff, reads and confirmed clearing. Preparation and matching run outside the lock. Retained results own references to immutable parsed originals and working evidence. Status from a rejected or failed attempt is separate from any prior successful slot. An inactive result ID cannot alias the replacement.

Retention uses the existing reconciliation work budget and a conservative estimate of retained columnar buffers. Admission can evict the previous slot to admit new work and exposes an explicit eviction notice. It does not change upload limits or claim a measured concurrency envelope. [Bounded result pages](../../src/diffiq/services/reconciliation_results.py) enforce row and payload limits. Unapplied parsing and rule drafts block a new attempt while the prior result keeps its applicability to the applied snapshot. Cancelled work, export protection, expiry, and hosting-specific cleanup still require their designated implementation and verification.
