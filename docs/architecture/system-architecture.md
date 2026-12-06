# System architecture

## System context and release boundary

Data engineers, analysts, and QA practitioners use a browser to submit one source and one target dataset, configure reconciliation, investigate discrepancies, and download reports. The Streamlit server processes the data within a single deployable Python application. Inputs are Excel workbooks or delimited files and optional reusable JSON configuration. Outputs include previews, validation feedback, execution progress, an authoritative completed result exposed through several views, and configuration and report downloads. A hosted server processes uploads server-side. A local server processes them in the user's environment. [Product overview](../requirements/product-overview.md) · [R01](../requirements/R01-data-source-selection.md) · [R17](../requirements/R17-security-and-data-privacy.md)

The approved architecture is a layered modular monolith. Calls cross logical boundaries in-process. The initial release requires no separate backend API, database, distributed processing, external object storage, message queue, Redis, Kubernetes, external AI or LLM service, or authentication infrastructure. Temporary resources and working state are session-scoped. Local execution is supported. Streamlit Community Cloud is proposed for initial public hosting and remains subject to runtime, isolation, and capacity validation. Container deployment is a possible alternative. [Technology stack](technology-stack.md#deployment-choices)

## Layers and ownership

| Layer | Component | Responsibility |
| --- | --- | --- |
| Presentation | Streamlit workflow | Guides source selection, parsing and rule configuration, preview and profiling, validation review and progress. Renders dashboard, detailed investigation, export options, and session interactions from application responses. |
| Application | Dataset management | Coordinates input selection, ingestion, replacement, reparsing, basic preview, and on-demand detailed profiling independently per side. |
| Application | Configuration management | Coordinates editing, import, export, compatibility checks, and effective settings for an execution. |
| Application | Validation orchestration | Coordinates preliminary checks, pending data-dependent checks, and the separate deduplication preview operation. |
| Application | Reconciliation orchestration | Controls execution against selected datasets and effective settings, coordinates the core pipeline, exposes stage progress, and publishes a complete successful result into the owning session’s latest-result slot. |
| Application | Result querying | Reads authoritative metrics, acceptance, lineage and outcomes. Applies applicable category, filter, search and sort operations to the full relevant result before pagination. |
| Application | Export orchestration | Selects result scope and format, checks resources, sends the selected result projection to the exporter, and manages generation and download. Filtered export uses the complete filter scope. |
| Application | Session management | Coordinates session-scoped state and access to uploads, configuration, execution and result resources. Coordinates reset and cleanup with resource management. |
| Application | Resource management | Applies capacity checks across workflow stages, enforces one active reconciliation per session and configurable application-wide capacity, and coordinates resource release. Shared admission accounting carries capacity information only. |
| Core | Schema and validation | Computes schema differences, validates mappings and mode rules, checks keys and conversion requirements at applicable gates. |
| Core | Preparation | Applies explicit normalization to working values, validates conversions, and applies independent deduplication and applicable reconciliation key policies. |
| Core | Matching and comparison | Dispatches the configured strategy, evaluates applicable paired values, and supplies evidence for occurrence or paired outcomes. |
| Core | Classification, metrics and acceptance rules | Classifies primary dispositions and secondary diagnostics, calculates authoritative metrics, and applies R12 acceptance rules to authoritative inputs. The evaluator receives authoritative metrics and quality evidence before publication. |
| Infrastructure and adapters | Input, output and resources | Implements workbook and delimited readers, configuration serialization, report rendering, session resource storage and temporary resource handling. Wraps concrete libraries at these boundaries. |

The dataset boundary carries parsed originals, stable original-record identities and references, ingested order, and the schema and metadata needed by consumers. It supports the same reconciliation operations for Excel and delimited inputs. The result boundary retains or provides access to effective configuration, original and working references, applicable outcomes, diagnostics, metrics, and acceptance. Session result storage owns version-bound provenance for the latest successful result under approved M-04. Physical layout, identifiers and retention mechanisms require validation. [R02](../requirements/R02-data-ingestion-and-parsing.md) · [R11-FR-011](../requirements/R11-reconciliation-engine.md#functional-requirements) · [R16](../requirements/R16-performance-and-scalability.md)

## Runtime interaction flow

```mermaid
flowchart LR
    U[Browser user] --> P[Streamlit workflow]
    P --> A[Application services]
    A --> I[Ingestion and configuration adapters]
    A --> S[Session and temporary resource adapters]
    A --> C[Core reconciliation operations]
    A --> Q[Authoritative session result]
    Q --> A
    A --> E[Report adapters]
    E --> A
    A --> P
    P --> U
```

The application invokes adapters through injected application-owned contracts and passes parsed inputs to the core. It receives core output, coordinates completed result access, and supplies projections to the dashboard, investigation and exporters. The result node denotes the session’s latest successful result slot. Publication transfers complete version-bound evidence into the slot. Physical storage remains design work.

## Source-code dependency direction

Arrows represent source imports or contract dependencies. Composition is an entry-point responsibility.

```mermaid
flowchart TD
    W[App entry point and composition] --> P[Presentation pages and components]
    W --> A[Application services and contracts]
    W --> I[Concrete infrastructure adapters]
    P --> A
    A --> C[Core reconciliation and shared domain models]
    I --> A
    I --> C
    C --> L[Python standard library and Polars where needed]
```

Application contracts cover I/O and session resources. The core owns domain semantics and works with in-process data. Adapter dependencies on application and core are limited to the contracts and data they implement or consume. Core and application services import zero Streamlit modules and zero concrete infrastructure adapters. Domain operations can run headlessly using parsed in-memory data. [Package dependency rules](project-structure.md#dependency-rules)

## Reconciliation lifecycle

1. **Select and ingest.** Validate untrusted uploads, apply each side's parsing settings and retain original values and references. Auto-select a sole worksheet and require a selection when several exist. Generate missing headers by original position and block malformed input with diagnostics and retry. Basic preview defaults to 100 records or all available records when fewer exist. Detailed profiling is optional. Reconciliation and profiling statistics use the full dataset. [R01–R03](../requirements/README.md#documented-specifications)
2. **Configure and run preliminary checks.** Resolve known mapping, schema, mode, settings and resource blockers before starting. Explicit exclusions resolve the applicable Strict structural differences and preserve valid reconciliation key roles. Inferred differences stay visible. Configured conversion needed to satisfy Strict remains pending until proven. Configuration compatibility stays pending while required data or checks are outstanding. [R05](../requirements/R05-schema-comparison.md) · [R06](../requirements/R06-column-mapping.md) · [R15](../requirements/R15-configuration-persistence.md)
3. **Prepare and finish data-dependent validation.** Use the selected settings and original references to create working data. Validate deduplication roles before removal, deduplicate as configured, and validate applicable reconciliation keys after normalization and deduplication. Enforce applicable invalid-key and residual duplicate policies before matching. Strict conversion blocking is the default. Under Report and continue, preserve records affected by failed deduplication conversions. A required failed Strict compatibility conversion still blocks. Any blocking preparation failure yields `VALIDATION_FAILED` before matching and successful publication. Deduplication preview is a separate operation and becomes stale when applicable input or settings change. Preparation reuse and physical invalidation design remain open. [R07](../requirements/R07-key-selection-and-validation.md) · [R08](../requirements/R08-duplicate-handling.md) · [R09](../requirements/R09-data-normalization.md) · [R11 validation gates](../requirements/R11-reconciliation-engine.md#preliminary-and-data-dependent-gates)
4. **Match and compare.** Select the approved strategy below. For eligible pairs, evaluate conversion errors and null handling first. For valid non-null values, apply exact, normalized, rounded, then tolerance precedence. Test rounded equality independently of tolerance. Use unrounded normalized operands for numeric tolerance, relative source denominator, ANY/ALL evaluation and numeric differences. Preserve rounded values for explanation where applicable. Original-null equality can remain exact, while normalization-induced null equality contributes a rule-based match. [R10](../requirements/R10-comparison-rules-and-tolerances.md)
5. **Classify and evaluate.** The stage that determines final disposition gives each original exactly one primary outcome on its own side. Secondary diagnostics can overlap. Side-only originals and retained conversion-error pairs are eligible. Invalid keys, unusable matching signatures or keys, excluded or unresolved reconciliation duplicates, and deduplicated records are outside eligibility. A retained error pair counts once in compared pairs and relevant denominators, separately from ordinary mismatches and exclusions. Undefined rates display as N/A and stay distinct from zero in structured output. Acceptance is independent of execution status. Strict requires defined 100% overall agreement and zero applicable disqualifiers, including unresolved requested deduplication. Accepted rules, explicit exclusions and intentional deduplication can coexist with Strict PASS. [R11 accountability](../requirements/R11-reconciliation-engine.md#eligibility-and-original-accountability) · [R12 rules](../requirements/R12-results-dashboard.md#business-rules)
6. **Publish and consume.** Dashboard, investigation and reports read the same completed execution result. Retain required execution and original references in detailed exports, including custom and filtered outputs. Preserve actual applicability of columns, pairs, occurrences, and metrics. Failures receive actionable diagnostics. Result views, export failures and subset selection leave stored outcomes, metrics and verdict intact. [R13](../requirements/R13-detailed-mismatch-analysis.md) · [R14](../requirements/R14-report-generation-and-export.md) · [R18](../requirements/R18-ui-ux-design.md)

| Strategy | Matching and attribution | Result implications |
| --- | --- | --- |
| Key-based | Pair by exact applicable normalized single or composite keys. Null keys never match. Apply R08 residual duplicate policy. Identical-first uses exact normalized ordinary comparison values before rounding or tolerances, with paired rules available only after unambiguous pairing. | Retain paired and side-only results. A failed key conversion under Report and continue excludes its original with diagnostics. An ordinary conversion error retains an established pair or stays secondary when an earlier disposition governs. |
| Row-position | Pair in eligible ingested order after applicable preprocessing. Warn when preprocessing may change alignment. | Retain ordinary-error pairs and their positions under Report and continue. Classify trailing originals as side-only, retaining any ordinary conversion error as a secondary diagnostic. |
| Keyless multiset | Group eligible selected values by deterministic equality after applicable normalization and rounding, with null equality required. Attribute exact original occurrences first, then rule-based same-signature occurrences, then net surplus. Break attribution ties by stable original-record order. Numeric and temporal tolerances are prohibited. | Publish occurrence groups, side coverage and original contributors without asserting business identity or producing paired cell statistics. Unusable signatures under Report and continue produce conversion exclusions with original accountability. |

[R04 comparison modes](../requirements/R04-comparison-modes.md) · [R11 exact-first attribution](../requirements/R11-reconciliation-engine.md#exact-first-keyless-occurrence-attribution)

## Architectural principles and integration boundaries

- **Separation of concerns and testability.** Presentation handles interactions, services coordinate use cases, core implements domain behavior, and adapters perform I/O. An application Facade can expose the workflow operations the UI needs. Inject adapters at composition and use the Adapter pattern at supported format boundaries. Core tests can exercise the same behavior without Streamlit or files.
- **Determinism and traceability.** Apply only explicit configuration to working values. Preserve immutable originals, stable references and diagnostics throughout the Pipeline, including removed and excluded records. Use Strategy where mode behavior varies. Add an interface or package when it serves a real boundary.
- **One authoritative result.** Preserve the run's effective settings and derived outcomes. Query and materialize details on demand. Dashboard summaries, investigation pages and exports share the same logical counts and traceability.
- **Session isolation and resource control.** Guard against concurrent duplicate runs in one session and unsafe application-wide capacity. Check resources during upload, preparation, execution, detail generation and export. Protect active work, release unused resources on applicable reset, replacement, failure, expiry and abandonment, and report actual stage and elapsed time. Timeout enforcement and safe cancellation remain design work.
- **Untrusted input and safe output.** Validate workbook archives before parsing. Read formula caches or configured formula text as data, report missing caches distinctly, and prevent active content or external links from executing. Validate imported JSON as declarative settings. Use safe spreadsheet text, spreadsheet-safe CSV by default, explicit warned raw CSV opt-in, escaped offline HTML, safe PDF text and valid structured JSON. Keep user-facing diagnostics actionable and sanitized. [R16](../requirements/R16-performance-and-scalability.md) · [R17](../requirements/R17-security-and-data-privacy.md)

## Open decisions and future extension

The application and core contracts are logical. Verify headless use, Streamlit session behavior and hosted capacity during implementation and deployment validation. Define physical contracts, outcome encoding, numeric representation and rounding, signatures, preparation caching, and mechanisms for approved retention and eviction in later designs. Batch 2 addressed acceptance handoff and inferred-type ownership. Resolve session expiry and active clearing, export schemas, benchmark targets and resource limits, UI layouts, and decision records in their assigned stages. [Planned work and audit findings](README.md#planned-subsequent-work)

Future sources or export formats can implement the corresponding boundary, and future modes can extend strategy dispatch and mode-specific validation. A future interface could reuse the application services. Persistent, distributed or externally integrated execution would require separate design decisions. [Deferred release capabilities](../requirements/future-enhancements.md)
