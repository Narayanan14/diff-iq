# Testing strategy

Use R01–R18 and the granular acceptance criteria as the expected-behavior baseline. Test the headless engine and application contracts independently of Streamlit, then verify integration across adapters, UI and exported artifacts. This document defines future checks. Current implementation and runtime verification remain pending. [Requirements traceability](../requirements/traceability-matrix.md) · [Technology baseline](technology-stack.md#approved-selections)

## Testing layers

| Layer | Responsibility and boundary |
| --- | --- |
| Unit | Exercise normalization, parsing options, validation, rule precedence, key logic, stage dispositions, metric and acceptance calculations using small independent oracles. Test service transitions with in-memory dependencies. |
| Integration | Connect core and application services with session and resource contracts and real input, configuration and export adapters. Check both validation stages, publish and failure transitions, and provenance in cross-format runs. |
| Property-based | Generate bounded cases with Hypothesis across supported inputs and rule combinations. Assert constrained invariants, shrink failures and preserve relevant seeds or minimized fixtures. |
| Regression | Preserve small synthetic fixtures for approved edge cases and confirmed failures. Record the issue, affected requirement/criteria and expected behavior. Exercise at the narrowest layer that reproduces the defect plus a consumer path when warranted. |
| Security | Verify trust-boundary controls with inert fixtures, isolated paths and synthetic sessions. Include lifecycle and logging. [Security verification matrix](security-and-privacy-design.md#control-verification-matrix) |
| Streamlit UI | Verify guided workflow, visible state and diagnostics, progress, result navigation, explicit rerun behavior and clearing controls. Confirm framework test harness compatibility and use controlled browser checks for behavior unavailable in a harness. |
| End-to-end | Start a candidate app and execute a synthetic upload-to-report workflow through each applicable mode, with representative validation failures and two-session isolation. Exercise local and proposed hosted behavior separately. |
| Performance | Run reproducible pytest-benchmark scenarios separately from routine checks, with correctness verification and measured resource evidence. [Benchmark strategy](performance-and-scalability-design.md#benchmark-strategy) |
| Export validation | Open, parse or inspect all five formats. Check scope, mandatory lineage, stable stored metrics and verdict, safe rendering and mode-specific data. Verify PDF summary-only, filtered scope beyond the displayed page, offline HTML, nested limits, exact value encodings and explicit failure without a partial successful artifact. Exercise scope preview parity, independent CSV files, manifest checksums, strict JSON, two-session authorized downloads and revocation. [R14 verification checkpoints](export-architecture.md#implementation-checkpoints) |

Use pytest as the base runner, pytest-cov for coverage evidence, Hypothesis for generated cases, pytest-benchmark for timings and psutil as a candidate process resource measurement tool. Confirm the locked Python 3.12 environment, framework harness coverage, adapter compatibility and reproducibility during implementation. Tools provide evidence only for executed checks. [Approved tool responsibilities](technology-stack.md#approved-selections)

## Requirement-to-test traceability

1. Record the requirement and granular FR, NFR or BR identifiers, the acceptance criteria being verified, the implementation boundary and stable test case references. Tests may cover several supported criteria if each assertion is attributable.
2. For an executed check, record revision, runtime, fixture or seed, scope, actual outcome and any skipped combination, unsupported host behavior or verification limit. Separate pass, failure, blocked, skipped and pending cases.
3. For regressions, link the confirmed finding, reproduction fixture, correction and subsequent result. Re-run affected criteria and representative consumer paths when contracts change.
4. Update implementation and verification statuses only when there is evidence at the required boundary. Leave unimplemented or unexecuted work in its existing status. A plan, documentation review or completed check on a different environment cannot establish runtime acceptance.

## Reconciliation correctness and independent fixtures

Build expected results from known input identities, group populations and hand-calculated counts. Record the expected outcome and applicable diagnostics before executing the system. Reuse the approved [worked verification cases](result-and-metrics-design.md#worked-verification-cases) and [R11 worked examples](../requirements/R11-reconciliation-engine.md#examples-and-edge-cases).

| Contract | Required assertions and representative baseline |
| --- | --- |
| H-01 validation gates | Preliminary blockers prevent initiation, pending checks allow preparation, and a blocking preparation result returns VALIDATION_FAILED without matching or successful publication. Cover required Strict compatibility conversions and mode validation under R11-AC-001–002 and R15-AC-004. |
| Original accountability and H-02 classification | Each original retains the same stable identity and original value. Each appears once per side in the mutually exclusive primary distribution. A record is never both matched and unmatched. Diagnostics may overlap without adding primary counts. Confirm approved eligible and excluded populations, including retained conversion-error pairs and matching-key or signature exclusions. Use [overlapping conversion errors](../requirements/R11-reconciliation-engine.md#stage-based-outcomes-with-overlapping-conversion-errors). |
| Keys, duplicates and alignment | Exercise null or failed key components, composite keys, duplicate policies and unresolved residuals. Validate that ambiguous grouping does not invent pairs and unresolved requested deduplication remains independently visible. Test row-position preservation when ordinary comparison conversion fails. Cover R04-AC-002–004 and R08-AC-005–009. |
| H-03 keyless attribution | Verify exact original occurrences first, then rule-based occurrences and net surplus. Account for multiplicities and stable original-order tie handling. Assert contributor traceability, no fabricated ordinary pairs and no paired or cell mismatch outcomes. Use [exact-first keyless worked case](../requirements/R11-reconciliation-engine.md#exact-first-keyless-occurrence-attribution). |
| Comparison precedence and H-04 | Exercise exact and rule-based matches, valid nulls and conversion failures under approved precedence. Verify rounded equality and tolerance independently, including the same unrounded normalized basis for differences and tolerance checks, source denominator and ANY/ALL. Use [rounding and absolute tolerance](../requirements/R10-comparison-rules-and-tolerances.md#independent-rounding-and-absolute-tolerance). |
| Metrics and acceptance | Reconcile original, eligible, paired, occurrence and overall units against independent arithmetic. Verify exclusions and retained error pairs land in the correct denominators. Check defined zero, zero-denominator UNDEFINED and inapplicable NOT_APPLICABLE, and report scope. Acceptance verdict is independent of execution status. A successful run may have a failing verdict, and incomplete execution cannot publish a successful result. Verify Decision 64 column populations and every configured criterion state. |
| Same evidence across consumers | Query dashboard, investigation and exports against one result ID and stored snapshot. Check filtered/paginated navigation, stable canonical counts and acceptance, original identity, retained result version and applicable record/cell/contributor references. Changing views or exporting cannot start a new reconciliation. |

[H-01 through H-04 decisions](../requirements/open-decisions.md#resolved-decisions) · [Pipeline and classification](reconciliation-engine-design.md#classification-and-eligibility) · [Result formulas](result-and-metrics-design.md#accountability-and-metrics)

## Property-based and metamorphic checks

| Property | Preconditions and limits |
| --- | --- |
| Key-based agreement under permutation | Shuffle only when the selected deduplication and duplicate policies do not use original order for selection or attribution. Compare canonical outcomes in a stable identity space and compare equivalent records when interchangeable contributors are allowed. |
| Keyless multiset agreement under permutation | With the same eligible multiset, check aggregate exact, rule-based and surplus counts independent of traversal order. Tie winners can change if the physical original order changes. Fix original records and ordering when checking deterministic contributor attribution. |
| Row-position sensitivity | Use an input permutation that changes eligible positional alignment and contains distinguishable records. Predict which pairs change; identical rows or coordinated permutations can produce equal outcomes. |
| Original preservation and conservation | For each completed run, original references and values stay stable, one primary disposition accounts for each original, and canonical pair or occurrence units reconcile to eligible populations. Evaluate diagnostic counts separately. |
| Metric bounds and direction | Check percentages in range where defined and treat zero denominator separately. Verify directional relative tolerances against the absolute source denominator. Do not assume swapping source and target preserves all outcomes. |
| Repeatability | With identical input versions, original order and effective configuration, compare deterministic lineage, outcomes and canonical counts. Execution IDs, timestamps and derived artifact metadata can differ. |
| Serialization round trip | Use supported schemas and the allowed declarative subset. Compare effective settings and applicable overrides after import with appropriate dataset evidence. Pending or invalid compatibility remains visible. |
| Filter, pagination and export consistency | Compare the ordered union of pages to the full filtered population. Reordering or paginating a view leaves authoritative metrics and outcomes unchanged. Exported rows match the selected scope and preserve original identity, required fields and semantic metric statuses. |

## Security and resource lifecycle scenarios

- Exercise spoofed, malformed and oversized uploads, archive expansion bounds, and unsupported configuration with inert fixtures. Verify contained failure, no partial publication and sanitized service responses.
- Inspect spreadsheet-safe output, explicit warned raw CSV, escaped HTML, safe PDF and structured JSON. Verify no external HTML dependencies. Use fixture markers and actual output inspection to compare exported representations to unchanged result values.
- Use two independent sessions and deterministic interleavings for admission, publication, download and clearing. Cover an explicit clear at the UI and service boundary during both active reconciliation and export, then after terminal release. Verify M-06 leaves expiry and abandonment handling intact.
- Exercise M-04 by replacing inputs, exporting the stale result and verifying its own dataset versions, then asserting atomic replacement or whole-result eviction. Check failed attempts and partial artifacts are never presented as successful. Inject stage failures, timeout signals and abandoned-session conditions and verify ownership and safe release. Measure real interruptibility separately from cooperative signaling.
- Check logs for permitted metadata and absence of synthetic sentinel records, key values, filenames, credentials or payloads. Keep sensitive data out of runtime test artifacts and shared caches.

[Security control verification](security-and-privacy-design.md#control-verification-matrix) · [R16 acceptance criteria](../requirements/R16-performance-and-scalability.md#acceptance-criteria) · [R17 acceptance criteria](../requirements/R17-security-and-data-privacy.md#acceptance-criteria)

## Test data

Use small deterministic synthetic files with independently calculated outcomes, explicit nulls and boundary values. Generate bounded property cases and preserve minimized regression inputs. Keep larger seeded benchmark data reproducible from a workload description. Keep application sample datasets synthetic and small enough for interactive use. Exclude confidential, production and employer-owned data from the repository, test artifacts and published evidence. [Repository test organization](project-structure.md#tests-documentation-and-repository-files)

## Proposed quality gates

| Execution path | Planned checks |
| --- | --- |
| Required CI once implemented | Ruff formatting and lint checks, mypy type checks, unit and integration tests, bounded property and regression cases, security regression checks, coverage reporting through pytest-cov, dependency audit through pip-audit, secret scanning, relative documentation and traceability checks, and architecture dependency checks. Fail a dependency check when core imports Streamlit or concrete adapter modules. |
| Candidate release verification | Applicable UI and end-to-end flows, artifact inspection and privacy and lifecycle checks on the proposed execution environment, using synthetic data. |
| Scheduled or manual | Full resource and benchmark matrix, concurrency and long-run lifecycle checks, output capacity and sanctioned platform compatibility. Record environment and evidence independently of routine CI. |

These are proposed future gates. Coverage is a review signal and has no approved numerical threshold. Release and runtime checks depend on a working candidate, compatible dependencies and an approved environment. [Delivery workflow](deployment-architecture.md#delivery-workflow)

## Decision 26 verification obligations

These are future checks except for the existing R01 selection boundary. Use synthetic fixtures and independently calculated results.

| Stage | Required verification |
| --- | --- |
| R01 selection | Retain zero-byte rejection under R01-AC-007. |
| R02 ingestion | Verify blank-line-only delimited inputs and blank worksheets are rejected after configured parsing. Verify valid header-only fixtures in both formats publish zero rows with preserved columns and a warning, and malformed headers still follow structural validation. Check kept originals and dataset-specific retry guidance. |
| R02 workbook safety | Exercise in-scope and out-of-scope missing caches, genuine blank cells, legitimately empty calculated values, available cached results, and cacheless formulas in explicit formula-text mode. Verify no execution, stale-cache warning, cell-level recovery details, and no automatic switch. Validate reliable cache evidence beyond a lone openpyxl `data_only` value of `None`. |
| R03/R05/R07 setup | Verify unavailable type evidence, preserved schema and normal mapping/key checks on header-only inputs. |
| R11/R12 execution and acceptance | Cross all three zero-record scenarios with all three modes. Include a populated side made wholly ineligible and a blocking-validation case. Check classifications, actual denominators, undefined versus inapplicable states, successful warning status, Strict failure and Informational status. |
| R13/R14/R18 consumers | Verify empty or side-only investigation, report metric states and verdict preservation, and actionable warnings and blockers in the workflow. |

## Decisions 27–41 verification obligations

| Stage | Prospective checks |
| --- | --- |
| R01/R02 encoding | All supported encodings, matched/conflicting BOM, BOM-less non-ASCII UTF-16/32 and unsupported binary fixtures. Confirm retry without re-upload. |
| R02 Excel | Independent native numeric, date/epoch/display, error and merge fixtures. Recalculated empty caches, absent and indeterminate caches, supported and unsupported formula representations and workbook namespaces. Bound real archive/worksheet/supporting-part reads. |
| R02 delimited | Complete logical-record detection with ties and single-column cases, manual override and no fallback, configurable strict grammar and widths, quoted-empty versus genuine null, physical spans across encodings and line endings, positional empty footer and pre-header fixtures. |
| R02 service and R18 UI | Explicit initial/apply/discard/retry, no automatic upload or rerun, side isolation, active reservation and stale completion fencing, failed applied version never reused, draft versus applied result freshness. |
| R03 and R07–R15 | Separate error/null profiling, role-specific error outcomes and Strict, identical-first safeguards, immutable provenance and consumer parity, applied options round-trip under M-03. Preserve outcome eligibility and reason distinction. |

These checks are pending. Keep decision 26 verification and its independently generated cache evidence requirements.

## Delimited blank and NUL verification

Trace Decision 39 to R02-AC-006 and R02-AC-013. Verify scope before empty-row filtering, explicit all-null versus physical blanks, stored markers, multiline blank content and unchanged malformed width rejection. Trace Decision 40 to R02-AC-010 and R17-AC-002. Use UTF-8 and wide/legacy fixtures to separate decoded NUL from encoded zero bytes. Verify original retention, safe diagnostics, no fallback and preserved binary rejection.

The headless automated suite covers both adapters and their lifecycle. Synthetic OOXML cases cover actual coordinates, Strict and Transitional identity, error and merge behavior, and cache and formula representations. For Decision 41, check actual native and cached errors in headers independently of reading mode and error policy, and exercise literal text and recovery. Independently generated Excel fixtures verify representative producer behavior. Broader producer coverage, UI, integrated acceptance and hosted resource checks remain pending.
