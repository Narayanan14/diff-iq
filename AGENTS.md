# DiffIQ engineering instructions

## Project overview

DiffIQ is a generic data reconciliation platform. The planned initial release compares one source dataset with one target dataset in a guided Streamlit workflow. It supports Excel workbooks (`.xlsx`) and configurable delimited text, including cross-format comparisons, in key-based, row-position, and keyless multiset modes. The approved scope includes preview and profiling, schema comparison, configurable mappings, keys, duplicate policies, normalization, comparison rules and tolerances, acceptance evaluation, discrepancy investigation, reusable JSON configuration, and Excel, CSV, JSON, PDF, and HTML reports. Keep processing and live results session-scoped. Use the [product overview](docs/requirements/product-overview.md) for release scope and inspect the repository to establish what is implemented and verified.

## Sources of truth

- Start with the [requirements index](docs/requirements/README.md) and [traceability matrix](docs/requirements/traceability-matrix.md). Read the applicable specifications, business rules, defaults, acceptance criteria, and [approved product decisions](docs/requirements/open-decisions.md#resolved-decisions) before implementing behavior.
- Use the [architecture index](docs/architecture/README.md), [requirements-to-architecture traceability](docs/architecture/requirements-architecture-traceability.md), and [ADR index](docs/architecture/adr/README.md) to locate the owning components, interfaces, and verification obligations. Check [implementation readiness](docs/architecture/implementation-readiness.md) for dependency order and outstanding validation.
- If authoritative sources conflict, identify the conflicting passages and affected behavior, then ask the product owner for clarification before implementing the disputed behavior.

## Architectural boundaries

Maintain one Python deployable as a layered modular monolith. Follow the [dependency direction](docs/architecture/system-architecture.md#source-code-dependency-direction) and [module ownership](docs/architecture/project-structure.md).

- Presentation owns Streamlit views and widget bindings. Call application services for workflow operations. Wire concrete implementations at the app entry point.
- Application services own explicit operations and I/O contracts. Orchestrate dataset selection and ingestion, configuration, validation, execution, session resources, result queries, and exports through the core and injected adapters.
- The reconciliation core owns domain rules, matching, classification, aggregation, and acceptance. Process source-independent dataset contracts with original lineage. Keep core and services free of Streamlit and concrete adapter imports. Shared domain models must remain independent of services and adapters.
- Infrastructure and adapters implement application contracts for parsing, configuration I/O, exports, and runtime resources. They may depend on the contracts and domain types they use. Keep format-specific I/O at these boundaries.
- Publish one authoritative result per successful execution. Use shared result queries for dashboard, investigation, and exports. Keep reconciliation and metric calculations out of presentation and exporters. Obtain approval before adding databases, queues, external AI services, separate backend services, or other infrastructure outside the approved design.

## Technology standards

Follow the [approved technology stack](docs/architecture/technology-stack.md). Use Python 3.12, Streamlit, Polars as the sole dataframe processing engine, and Pydantic v2 for typed boundaries. Keep openpyxl at the Excel ingestion boundary and use Polars and the standard library for delimited ingestion. Follow the approved export choices, including XlsxWriter, ReportLab, Jinja2 and Plotly, and Polars and standard-library serialization for applicable CSV and JSON outputs.

Use the approved development stack when initialized, including uv and the lockfile, pytest, Hypothesis, Ruff, mypy, and GitHub Actions. Confirm setup, versions, installed dependencies, and supported commands from the repository and environment before use. Justify dependency changes against the approved architecture and verify compatibility in the resolved environment.

## Development workflow

1. Understand the objective and identify applicable requirement IDs and acceptance criteria.
2. Review the relevant architecture and ADRs. Identify dependencies, implementation gates, and material decisions.
3. Inspect existing code, tests, and tool configuration. For significant work, establish a focused implementation and verification plan. Keep trivial changes lightweight.
4. Implement the smallest coherent change that satisfies the approved scope. Avoid unrelated edits and speculative capabilities.
5. Create or update relevant automated tests and execute applicable verification. Review the diff for correctness, security, and maintainability.
6. Update affected documentation and traceability. Report actual outcomes, limitations, and remaining work.

## Coding standards

Use descriptive names, type annotations, explicit interfaces, and small cohesive functions and modules. Separate domain policy from I/O and UI concerns. Inject dependencies where it keeps boundaries explicit or improves testability. Follow established exception handling and provide actionable, sanitized errors. Minimize global mutable state, reuse shared logic, and add abstractions only when they clarify an existing responsibility. Use comments to explain non-obvious decisions and invariants. Follow established repository conventions and tooling configuration as they are introduced.

## Reconciliation correctness

Use the applicable requirements and approved decisions, especially [R10](docs/requirements/R10-comparison-rules-and-tolerances.md) and [R11](docs/requirements/R11-reconciliation-engine.md), with the [engine design](docs/architecture/reconciliation-engine-design.md) and [result and metrics design](docs/architecture/result-and-metrics-design.md).

- Preserve originals unchanged and carry stable internal record IDs and source lineage through working transformations and outputs. In completed runs, assign every original on each side exactly one primary disposition at the determining stage. Keep overlapping diagnostics separate from primary counts.
- Apply preliminary blockers before execution and data-dependent preparation gates before matching and successful publication. Preserve approved preprocessing order, duplicate policies, and pairing or occurrence semantics. Never manufacture pairs. Apply keyed identical-first matching using exact applicable normalized values before paired rounding or tolerance.
- Classify conversion failures by policy, stage, column role, and mode. Strict conversion blocking is the default. Under Report and continue, preserve established ordinary-error pairs and positional alignment, exclude originals with unusable matching keys or signatures, and preserve records affected by failed deduplication conversions. Required failed Strict compatibility conversions still block.
- Keep side-only originals and retained conversion-error pairs eligible. Track invalid keys, unusable matching signatures, excluded or unresolved reconciliation duplicates, and deduplicated originals outside eligibility with full accountability. Count retained error pairs once in relevant compared counts and denominators, separately from matches, ordinary mismatches, and exclusions.
- For cell comparison, handle conversion errors and nulls first. For valid non-null operands, apply exact, normalized, rounded, then tolerance precedence. Evaluate rounded equality independently. Use unrounded normalized operands for numeric tolerances and differences, including the relative source denominator and ANY/ALL evaluation.
- In keyless mode, attribute exact original occurrences first, then rule-based occurrences within the same signature, then net surplus. Use stable original-record order for ties, preserving multiplicity and contributors. Keyless uses null equality and occurrence metrics, with no paired cell statistics or numeric or temporal tolerances.
- Use the authoritative denominator for each metric and preserve defined zero, undefined, and inapplicable states. Display undefined rates as `N/A` and explicitly encode each in-scope machine-readable metric as `DEFINED`, `UNDEFINED`, or `NOT_APPLICABLE` with numeric values only for defined metrics. Evaluate acceptance independently of execution status from authoritative metrics and quality evidence.
- Pin input versions and an immutable effective configuration for each execution. Keep the latest successful result complete and session-owned subject to the approved retention policy. Preserve its provenance when stale and query that same result for investigation, dashboard, and reports. View filters and export settings must leave stored outcomes, metrics, and verdict intact.

## Decision management and implementation gates

Distinguish approved product decisions and architectural decisions from proposed implementation mechanisms, deferred product decisions, and unverified technical assumptions. Document significant implementation trade-offs and assumptions. Make routine choices within approved boundaries and seek approval for material product behavior changes or architectural deviations.

Obtain product-owner resolution before crossing these [mandatory implementation gates](docs/architecture/implementation-readiness.md#mandatory-implementation-gates). Preserve the open status in the [decision log](docs/requirements/open-decisions.md#open-audit-findings) until an approved resolution is recorded.

| Decision | Must be resolved before |
| --- | --- |
| M-02 | R02 ingestion implementation, including any R01 integration that depends on R02 behavior |
| M-03 | Configuration implementation |
| M-01 | Metrics and configurable acceptance implementation |

## Testing and verification

Follow the [testing strategy](docs/architecture/testing-strategy.md) and link automated checks to applicable requirement and acceptance criteria IDs.

- Use unit tests for rules and boundaries, integration tests for in-process workflows and real adapter boundaries, property-based tests for invariants and determinism, and regression tests for confirmed defects.
- Use synthetic fixtures and independently derived expected reconciliation outcomes. Cover boundary values, failure paths, mode-specific outcomes, and complete original-record accounting.
- Exercise untrusted input handling, session isolation, resource cleanup, and output encoding in security tests. Check workflow and state transitions in UI tests. Validate report format, scope, completeness, metric states, provenance, and safe encoding. Benchmark relevant workloads with a recorded environment and workload.
- Run relevant existing tests after changes and record the commands and observed results. Preserve meaningful assertions and coverage. Never weaken, remove, skip, or change expectations to conceal a failure. Report unavailable checks and distinguish static review from executed runtime verification. Claim passing tests only after successful execution.

## Security and privacy

Enforce the [security and privacy design](docs/architecture/security-and-privacy-design.md) at the owning boundaries.

- Treat uploaded datasets and configuration as untrusted data. Validate format, structure, and resource cost before processing. Never execute uploaded content.
- Isolate data and resources by session. Use explicit ownership and safe cleanup for temporary resources, including active, failed, expired, and abandoned work. Keep sensitive dataset contents out of global caches.
- Disable explicit session clearing in the UI during active reconciliation or export generation, explain why, and reject it at the application boundary. Re-enable confirmed clearing after active work completes, fails, or safely terminates. [Session lifecycle](docs/architecture/session-and-state-management.md)
- Apply format-specific export encoding and injection prevention. Sanitize logs and errors. Keep hardcoded credentials, confidential data, and production datasets out of source control. Prevent external transmission of dataset contents through analytics or AI services. Avoid claims of regulatory compliance or guaranteed secure deletion.

## Performance standards

Follow the [performance and scalability design](docs/architecture/performance-and-scalability-design.md). Use vectorized Polars operations where practical. Avoid unnecessary per-record Python objects and nested row-by-row reconciliation loops. Bound admission, processing, and result materialization while preserving full-population matching and duplicate semantics. Use backend pagination and lazy investigation queries. Keep presentation reruns, view changes, and export requests from triggering unintended reconciliation. Reject workloads or report failures explicitly when limits prevent completion. Never silently truncate datasets or reports. Preserve correctness when optimizing and distinguish proposed targets from measured results.

## Documentation and traceability

Update affected documentation for implementation and acceptance verification status, architecture, public interfaces, configuration, user-facing behavior, setup and execution, and known limitations. Preserve requirement IDs and approved decision history. Change implementation and test status only with supporting evidence. Link to canonical documentation and record each new decision in its owning source.

## Git workflow

Inspect status before modifications and preserve unrelated user changes. Review diffs before staging, stage only intended files, and review the staged scope. Use meaningful Conventional Commit messages and coherent commit boundaries. Keep secrets, datasets, generated reports, and temporary files out of commits. Commit and push only with task or standing product-owner authorization. Never fabricate history. Obtain explicit authorization before destructive Git operations, history rewrites, or force pushes. Follow the branching and review workflow applicable to the task. Verify the resulting commit, working tree, and upstream synchronization when performing Git operations.

## Definition of done

For significant work, confirm that approved scope and applicable acceptance criteria are satisfied, architectural and security boundaries hold, relevant tests are added or updated, and required checks have run. Review the change, update affected documentation and traceability, disclose limitations, and complete and verify authorized Git operations. Report unmet conditions. Track implementation, testing, deployment, and release readiness independently.

## Completion reporting

Report the objective, changed files, requirement IDs addressed, material decisions, verification commands actually executed and their results, outstanding failures or blockers, assumptions and limitations, Git status and commit information where applicable, and the next step. Use observed evidence for test, benchmark, model, and deployment claims.
