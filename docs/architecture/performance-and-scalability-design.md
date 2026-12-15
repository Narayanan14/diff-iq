# Performance and scalability design

DiffIQ targets Small and Medium workloads using in-memory, column-oriented execution in one deployable Python application. Large workloads depend on width, rules, equipment and validated limits. Polars is the sole primary dataframe engine. Originals, outcome completeness and deterministic matching remain correctness constraints at every size. [R16](../requirements/R16-performance-and-scalability.md) · [Core pipeline](reconciliation-engine-design.md#processing-pipeline)

## Workload scope and provisional targets

| Record count per dataset | Category and scope |
| --- | --- |
| Up to 10,000 | Small, initial target |
| Above 10,000 through 100,000 | Medium, initial target |
| Above 100,000 through 1 million | Large, conditional on workload and capacity |
| Above 1 million through 10 million | Very large, no capacity guarantee |
| Above 10 million | Massive, no capacity guarantee |

The following R16 engineering targets assume unique reconciliation keys, 20 comparison columns, basic rules and suitable resources. Measure reconciliation separately from parsing, optional detailed profiling and report generation. The million-record case is exploratory. It does not set an upload allowance.

| Records per dataset | Proposed reconciliation target |
| ---: | --- |
| 1,000 | Under 1 second |
| 10,000 | Under 3 seconds |
| 100,000 | Under 15 seconds |
| 500,000 | Under 60 seconds |
| 1,000,000 | Under 120 seconds |

| Setting | Status |
| --- | --- |
| 50 MB per file, 100 MB combined | Proposed configurable upload limits |
| 500,000 records, 200 columns and 10 million cells per dataset | Proposed configurable dimensions. All applicable bounds and combined load checks apply. |
| One active reconciliation per session | Approved rule. Application-wide concurrency and resource thresholds require validation. |
| 120 seconds for reconciliation execution | Proposed engineering target. How to enforce a deadline and stop work safely remains open. |
| 100-record dataset preview default | Approved default. Preview size affects display only. |
| Detailed pages of 25, 50, 100, 250 or 500, default 100 and maximum 500 | Proposed display settings pending usability and performance validation. |
| Configurable 30-minute inactivity timeout | R17 proposal pending lifecycle validation. Preserve active operation protection. |

These targets and limits are planning inputs. [Scoped local verification](../requirements/traceability-matrix.md#default-preparation-resource-regression) covers one synthetic keyed Excel workload family. Deployment capacity still requires qualification. A workload below any one limit may still exceed another, such as cell volume, estimated peak memory or combined process capacity. [R16 configuration and defaults](../requirements/R16-performance-and-scalability.md#configuration-and-defaults) · [R17 configuration](../requirements/R17-security-and-data-privacy.md#configuration-and-defaults)

## Processing strategy

| Stage | Candidate execution approach | Correctness or admission boundary |
| --- | --- | --- |
| File ingestion | Validate byte and format bounds first. Decode, parse and project tabular data with the approved adapters. Batch adapter reads where practical and materialize a validated columnar dataset and stable original-record references. | Parsing batches still belong to one complete dataset. Match against the full eligible population. Count rows, columns and cells as ingestion proceeds. |
| Schema inference | Compute required type evidence over original dataset versions and applicable columns through core schema analysis. Reuse only applicable evidence bound to the version. | Detailed profiling is optional. Configured conversion types remain explicit and separate. |
| Preview and profiling | Produce basic metadata and a bounded display slice. On demand, use column aggregations for full-population profiling and compute expensive statistics only when requested. | Preview limits never change the logical input population. Profile and inference evidence are invalidated under the existing version rules. |
| Normalization and conversion | Apply Polars expressions to selected columns and vectorize temporal and numeric conversions where validated. Preserve null and conversion-failure distinction, stable IDs and explanations in working evidence. | Keep originals unchanged. Validate effective conversion behavior and applicable Strict checks before matching. |
| Deduplication | Group on the required keys or exact original values, preserve group evidence and order explicitly for policies that depend on ingestion order. | Evaluate applicable deduplication keys and ordering before removal. Retain unresolved evidence. Require global duplicate visibility. |
| Key-based matching | Filter by eligible disposition, identify duplicate groups globally, and join single or composite valid keys. Use grouped exact-first and unambiguous residual logic for applicable duplicate policies. | Avoid Cartesian expansion of ambiguous residuals. Exact normalized key equality and stage-based dispositions apply. |
| Row-position matching | Derive eligible positions from original ingestion order after applicable preprocessing and align corresponding positions. | Ordinary comparison conversion failure preserves the position. Include trailing originals and preserve original references. |
| Keyless multiset matching | Aggregate selected normalized and appropriately rounded values with occurrence counts. Verify equality if hashing is used, attribute original occurrences exact-first and retain deterministic contributor references. | No numeric or temporal tolerance. Preserve multiplicity and net surplus globally. No synthetic pair or cell output. |
| Cell comparison | Compare applicable columns over admitted pairs using expressions or bounded column batches. Retain primary outcome, rule and diagnostic evidence and distinguish unavailable values from nulls. | Preserve precedence and independent rounding/tolerance evaluation. Tolerance and numeric differences use unrounded normalized operands. |
| Classification, metrics and acceptance | Build one original-side disposition per record and group applicable units for counts and rates. Aggregate overlapping diagnostics separately. Evaluate acceptance from canonical metrics and quality evidence. | Preserve stage-based eligibility, denominator and applicability rules, M-01 boundaries and verdict independence. |
| Result investigation | Use result-scoped projections, columnar filters, searches and stable sort before backend pagination. Materialize detailed difference evidence for the requested view. | Evaluate relevant scope before slicing. Preserve complete outcome evidence and never replace calculations with view statistics. |
| Export generation | Query the selected authoritative scope. Apply independent preview, query, writer, staging, retained-bundle and delivery budgets. Write incrementally where feasible. Use a separate temporary artifact until complete. | Exports preserve result metrics, provenance and scope, including qualifying rows beyond the first page. Reject generation that cannot complete safely. |

Use columnar expressions and aggregation in place of per-record Python objects or nested pair comparisons. If reading or writing by batches, maintain full-population semantics at matching and aggregation boundaries. Independent chunk matching can miss cross-boundary keys and duplicates. A future partition-aware engine needs a separate design that demonstrates equivalence. [Original and working contracts](data-model-and-contracts.md#dataset-and-lineage) · [Mode invariants](reconciliation-engine-design.md#matching-strategies) · [R16-BR-001–003](../requirements/R16-performance-and-scalability.md#business-rules)

## Memory and retained result evidence

Estimate peak live resources rather than only final frame size. Include decoded values and string widths, original versions, normalized columns and masks, joins, sort and group intermediates, skew and duplicates, diagnostics, cell outcomes, selected report size and writer buffers. Include simultaneously pinned old and new result evidence during replacement and other active sessions. Sample estimates during expensive stages and enforce only validated configured limits. Free intermediate resources when no active owner needs them.

| Candidate | Benefit | Risk and validation |
| --- | --- | --- |
| Share pinned immutable columnar input versions | Avoid full copies and retain original-value traceability. | Retaining one version can keep larger backing resources alive. Verify lifetimes, per-session accounting and release after replacement. |
| Result-owned columnar evidence | Can keep a compact immutable subset of working evidence and simplify ownership. | Copying can increase peak memory. Verify exhaustive required original, cell, diagnostic and contributor access. |
| Compact status columns, encoded categories, or validity and outcome bitmaps | Preserve completed decisions without an eagerly expanded object per cell. | Compare memory, access cost, applicability and reconstructability on sparse and dense cases. Physical encoding remains open. |
| Lazy detail materialization from pinned evidence | Limits interactive and format-specific copies. | Budget query and export amplification. Reconstruct displayed values or explanations without rerunning matching, rewriting outcomes or changing stored metrics. |

M-04 permits one latest successful result per session subject to capacity. A candidate result publishes only when complete, while authorized in-flight operations retain required references. On capacity eviction withdraw access atomically before releasing evidence and inform the user. No partial result or report is presented as complete. [Hybrid representation](result-and-metrics-design.md#hybrid-representation) · [Latest-result retention](session-and-state-management.md#latest-result-retention)

## Resource admission and lifecycle

- **Apply layered checks.** Check uploads and combined bytes, parser dimensions and archive expansion, preparation estimates, run admission, detail materialization, and export limits. Reserve projected capacity at the application boundary before work. Account for concurrent operations and separate export budgets. The resource manager shares aggregate reservations and counters only. Sensitive operation state stays session-owned.
- **Handle capacity explicitly.** Admit at most one active reconciliation per session. When application-wide or operation capacity is unsafe, reject or defer with a busy explanation and a corrective option. Immediate rejection with explicit retry is a candidate for a simple initial deployment. Thresholds, throttling and reject-versus-defer behavior remain open for validation. No persistent queue or worker service is part of this design.
- **Report actual progress.** Emit current and completed stages and elapsed time. Present workload percentages or completion estimates only with a verified basis. Streamlit reruns read operation state and send explicit commands. View changes and repeated exports cannot trigger reconciliation.
- **Treat deadline and cancellation separately.** An elapsed-time check or cooperative stop request can prevent later stages or publication, but may not interrupt an in-process parser, writer or native expression immediately. A true enforcement mechanism needs verified interruption or isolation and safe state transfer. Report a timed-out run as FAILED and keep reservations and resource ownership until execution reaches a safe terminal point. Expose user cancellation only after safe support is validated. No automatic expensive retry.
- **Release in terminal paths.** Account for active operations until their actual completion, failure or safe termination. Coordinate reservation release, late-publication guards, cleanup of temporary files and expiry or abandonment. M-06 blocks explicit clearing in the UI and session boundary during reconciliation or export. It leaves expiry and abandoned-session management independent. Browser disconnect alone does not establish safe release.

[Resource and failure requirements](../requirements/R16-performance-and-scalability.md#functional-requirements) · [Session admission and reruns](session-and-state-management.md#streamlit-reruns-and-application-integration) · [Security and lifecycle checks](security-and-privacy-design.md#control-verification-matrix)

## Reconciliation work estimates

The engineering defaults are 256 MiB of estimated work and 2,000,000 component cells. Execution admission sums both sides and includes decoded originals, lineage, row evidence, active column work, downstream projections and enabled deduplication. The inner normalization check applies its limits to the selected preparation columns for that call. It shares the column cost model with admission. [Execution admission](../../src/diffiq/services/comparison_setup.py) · [Cost model](../../src/diffiq/domain/reconciliation_preparation.py) · [Column preparation](../../src/diffiq/domain/normalization_prepare.py)

The column estimate allows for decoded input and row-count-dependent evidence and scratch. Unchanged evidence uses Polars projections with one typed column aligned at a time. Active transformations retain higher allowances for Python cell work and expansion, including a higher decoded-size factor for Unicode. Admission adds scratch for equality tokens and mode-specific projections. Unused columns contribute to the pinned original buffers. Exact-record deduplication adds grouping work and component cells across the full original width. The application reserves room with any retained result and checks publication size separately.

These estimates represent guarded work and do not measure process residency. Local process measurements and their scope are recorded in the [targeted regression evidence](../requirements/traceability-matrix.md#default-preparation-resource-regression).

## Interactive workload

Dataset previews and investigation tables expose bounded projections. Filter and search the complete relevant outcome relation, sort the filtered population, and then slice a page. Use version-bound sort and filter context for consistent navigation. Detailed profiling is on demand and evaluates its full applicable population. Export from the selected result and filter scope, with format-specific row, column, writer and browser resource checks. Handle failed or unsupported requests explicitly. Complete output can use an approved alternative format or scope chosen by the user. [Result query design](result-and-metrics-design.md#result-query-and-consumption) · [Export orchestration](export-architecture.md#orchestration-and-adapter-contract)

## Benchmark strategy

Create seeded synthetic workload specifications with known results. Use separate benchmark lanes for ingestion, detailed profiling, reconciliation, result queries and reports. Repeat in the same declared environment, record cold versus warm runs where relevant and label target-specific conditions.

| Scenario | Variables and correctness evidence |
| --- | --- |
| Identical and shuffled pairs | Run the provisional 20-column unique-key sizes. Verify exact counts, source/target accountability and consistent order-independent outcomes under the applicable policies. |
| High mismatch and wide data | Vary width, changed-cell density and diagnostic volume. Compare original and eligible counts, cell outcomes and metric denominators. |
| Composite keys and duplicate-heavy groups | Vary key width, skew, multiplicity and applicable duplicate policy. Include cross-batch groups and ambiguous residuals. Verify no missing or fabricated pairings. |
| Normalization and tolerance | Vary string lengths and conversions. Exercise numeric and temporal tolerance boundaries in paired modes. Verify precedence, exclusions and rounding independence. |
| Keyless multiset | Vary signature multiplicity, nulls, mixed exact/rule-based contributors and surplus. Verify equivalence under input permutations with correct attribution and no paired metrics. |
| Excel ingestion and profiling | Vary file shape, workbook width, size and valid cached/text mode input. Measure parsing and metadata separately from optional detailed profiling. |
| Investigation and export | Vary full and filtered scopes, output formats, and detailed representations. Check complete record counts, mandatory traceability and stable canonical metrics. Measure query, writer, staging, transport and client memory independently. Qualify the final R18 workflow and keep configured upload and provisional detail limits distinct from supported capacity. |
| Concurrent sessions | Combine idle retained results, active runs and exports. Exercise peak replacement, busy handling, session isolation and terminal release. Record offered versus admitted load. |

For each run record the revision, generator seed, dataset dimensions and characteristics, execution configuration, mode, versions and environment, CPU and available memory, per-stage and total times, peak memory, throughput with its unit, and logical or physical result size with the measurement method. Use approved pytest-benchmark for reproducible timing and evaluate psutil sampling for process memory, including sampling limitations and concurrent baselines. Check each result against the fixture oracle before counting timing evidence. Record rejection, failure and incomplete output separately from successful throughput. Publish measured comparisons only after running the suite under a specified environment. [R16-AC-010](../requirements/R16-performance-and-scalability.md#acceptance-criteria) · [Testing strategy](testing-strategy.md)

## Ingestion admission and provisional units

Current R01 uses 50 MiB (52,428,800 bytes) per file and 100 MiB (104,857,600 bytes) combined. The R16 50/100 MB text denotes proposed upload limits. Keep exact byte units explicit as settings are consolidated. During R02 admission reserve peak live old and candidate versions, decoded buffers, worksheet support tables, original references and active owners. Enforce actual field, logical record, row, column, cell and archive work bounds before unsafe allocation, release candidates on failure and retain authorized originals. No hosted capacity is established.
