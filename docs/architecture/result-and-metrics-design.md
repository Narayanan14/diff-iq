# Result and metrics design

A completed execution publishes one immutable logical result with execution metadata, effective configuration and version-bound input provenance. Dashboard, investigation and export consume it through session-scoped application queries. [R11-FR-011 and R11-BR-009](../requirements/R11-reconciliation-engine.md) · [R16-FR-002](../requirements/R16-performance-and-scalability.md#functional-requirements)

## Hybrid representation

| Logical relation or envelope | Required content and relationships |
| --- | --- |
| Execution envelope | Execution ID, application version, start time, duration, terminal status, mode, effective configuration, relevant warnings and validation evidence. |
| Inputs and schema | Source/target dataset version IDs, immutable file and worksheet metadata and SHA-256 checksums, original and effective prepared representations or sufficient read-only references, mappings, keys, exclusions and schema comparison results. |
| Original dispositions | One row per original identity and side. Primary outcome, stage/disposition reason, eligibility or equivalent derivation, and optional link to an established pair, occurrence group, duplicate group or audit entry. Distinguish pair conversion errors and excluded conversions logically even when they share a primary label. |
| Established pairs | Stable result-scoped pair reference, source and target original references, applicable reconciliation key or working position context, and pair outcome. Present only for paired strategies. |
| Applicable cell outcomes | Pair reference and mapped comparison column identity, one primary cell status, applicable conversion or null evidence, rule explanation and access to original and working values and relevant differences. Compact storage can retain statuses and references and derive display detail from pinned data and rules. |
| Occurrence groups and contributors | Verified deterministic equality group, selected-value context, eligible multiplicities by side, exact and rule-based matched counts and net surplus, with original contributor references and attributed outcomes. Keyless groups carry no ordinary pair or cell relation. |
| Diagnostics and deduplication | Stage, reason and severity, original association and applicable column, group, type, settings and value evidence. Deduplication audit connects retained/removed or unresolved originals and records relevant strategy, ordering and rules. |
| Aggregates and acceptance | Side-accountability counts, canonical unit counts, mode-specific quality and column statistics, metrics with applicability, and stored acceptance verdict, criteria, expected/actual values and outcomes. |

Store original and working values columnarly and refer to them from compact outcome and diagnostic structures. Prefer projections, selective detail materialization and shared references to copying full source and target records into every category. Store the evidence necessary to reproduce explanations, preserve original associations and verify logical completeness. Deriving a display difference from pinned unrounded normalized values is a read operation. Classifying cells again or changing measured populations is outside query scope.

Physical status codes, bitmaps, integer encoding and file or memory backing remain candidates. Validate capacity, working-memory peaks, access patterns, deterministic reconstruction and export completeness before selection. [Data model and contracts](data-model-and-contracts.md#execution-and-result-models) · [R13](../requirements/R13-detailed-mismatch-analysis.md) · [R14 mandatory export traceability](../requirements/R14-report-generation-and-export.md#business-rules)

## Accountability and metrics

Maintain independent original populations by side. Each original contributes to exactly one primary category. An established pair counts once as a comparison unit and each member counts once on its own side. Keyless matched counts use occurrences, with one contributor per side for each attributed match unit and no assertion of business identity. An eligible side-only record or surplus occurrence counts as one overall unit.

| Count | Paired modes | Keyless mode |
| --- | --- | --- |
| Original source and target, `Os` and `Ot` | Original ingested counts independently by side | Same |
| Exact and rule-based matches, `X` and `R` | Counts of exact pairs and pairs accepted through rules | Counts of exact and rule-based matched occurrences with multiplicity |
| Matched units, `M` | `X + R` | `X + R` |
| Ordinary mismatched pairs, `D` | Established pairs classified `MISMATCH` | Inapplicable |
| Retained conversion-error pairs, `C` | Established pairs classified `CONVERSION_ERROR` | Inapplicable |
| Compared pairs, `P` | `M + D + C` | Inapplicable |
| Source-only and target-only, `S` and `T` | Eligible unpaired originals on the respective side | Eligible net surplus occurrences on the respective side |
| Eligible source and target, `Es` and `Et` | `P + S` and `P + T` | `M + S` and `M + T` |
| Overall units, `U` | `P + S + T` | `M + S + T` |

| Rate | Calculation | Applicability |
| --- | --- | --- |
| Overall match rate | `100 × M / U` | All modes |
| Overall Unmatched Rate | `100 × (S + T) / U` | All modes. [Decision 65](../requirements/open-decisions.md#decision-65--overall-unmatched-rate) |
| Paired match rate | `100 × M / P` | Key-based and row-position |
| Eligible source and target coverage | `100 × M / Es` and `100 × M / Et` | All modes |
| Original source and target coverage | `100 × M / Os` and `100 × M / Ot` | All modes |

An applicable rate with zero denominator is undefined and displays as `N/A`. Carry a distinct applicability state and, for defined rates, the evidence necessary to test exact criteria independently of display rounding. Keep defined zero distinct. Keyless paired metrics, key metrics and ordinary cell and column mismatch statistics are inapplicable. Row-position has applicable pair and column statistics without reconciliation key metrics. Decision 23 requires explicit DEFINED, UNDEFINED or NOT_APPLICABLE for metrics within the selected machine-readable report scope. Physical format encodings remain subject to design and validation. [Export metric states](export-architecture.md#undefined-metrics-and-l-02) [R11 metric formulas](../requirements/R11-reconciliation-engine.md#metric-formulas) · [R12-BR-007–008](../requirements/R12-results-dashboard.md#business-rules) · [R14-BR-001](../requirements/R14-report-generation-and-export.md#business-rules)

### Quality, preprocessing and columns

- Report intentional deduplication by side and audit group, separate from quality exclusions. Track invalid-key exclusions, duplicate exclusions and unresolved residuals, and unusable matching-key or keyless-signature conversions separately when applicable. Each removed or excluded original remains in its original count outside eligibility. Retained error pairs stay eligible and are absent from ordinary mismatch and exclusion counts.
- For applicable key-based duplicate metrics retain distinct duplicate groups, original member counts and excess counts with the governing group and processing stage available. Keep independent deduplication audits and unresolved requested operation counts distinct from unresolved reconciliation duplicate groups. Preserve R07 open key-statistic populations and denominators.
- Aggregate diagnostic occurrences and counts of distinct affected originals separately. An ordinary error on an invalid-key, side-only, or excluded/unresolved duplicate original stays secondary. Overlapping diagnostics cannot add originals to primary totals.
- In paired modes compute column counts from the authoritative primary cell outcomes for each included mapping, distinguishing exact, normalized, rounded, tolerance and null matches, value and null mismatches, and conversion errors. Use all pairs evaluated for that mapping, including error cells, as the denominator under [Decision 64](../requirements/open-decisions.md#decision-64--column-outcomes-and-configurable-acceptance). Preserve separate counts for ordinary mismatches and error cells. Excluded comparison columns make no ordinary column contribution.

[R07](../requirements/R07-key-selection-and-validation.md) · [R08-FR-001 and R08-FR-006](../requirements/R08-duplicate-handling.md#functional-requirements) · [R11-BR-006–007](../requirements/R11-reconciliation-engine.md#business-rules) · [R12-FR-006–007](../requirements/R12-results-dashboard.md#functional-requirements)

## Result provenance and retention

**M-04 Option B is approved.** The completed result owns its immutable execution configuration, input identifiers, required metadata and the logical dependency on its original and prepared input versions. The execution orchestrator pins those versions at initiation. At successful publication, result storage takes responsibility for the published result's retained resources. Session/resource management coordinates release and the storage adapter manages backing resources. Core owns result semantics, and concrete resource lifetime stays outside the core. Pinning describes the logical guarantee that referenced data stays available to its owner, independent of physical backing.

| Resource or state | Ownership and transition |
| --- | --- |
| Active input | Dataset management owns the active reference for each side. Replacement or reparse creates a new immutable input version and invalidates dependent readiness and previews. |
| Execution input snapshot | In-flight execution owns references to the pinned versions and effective settings. Active slots can never substitute for them. |
| Completed result | Keep at most one accessible completed result per session, the latest successful execution. Result storage owns or holds references to its complete version-bound evidence. Resolve records by owning session, result, dataset version and record identity. Verify association before access. |
| Result stale relative to active setup | Mark the retained result stale after input replacement, reparse or execution-affecting configuration change. View and export preferences leave freshness unchanged. Preserve outcomes, acceptance and original input versions. |
| Result invalidation and cleanup | Unavailable or invalid references fail explicitly. Eviction under capacity pressure revokes result access with user notification before release. Explicit clearing and expiry remove the result, with explicit clearing unavailable during active reconciliation or export generation. Resource management releases unused resources after their last applicable owner releases them, protecting active reconciliation and exports in accordance with R17. |

If required backing evidence is missing, withdraw access to the entire result and return an unavailable-result diagnostic. Resolve only within the result’s pinned input version and verify the record ID in that version. Check ownership when opening a result, reading details and beginning an export. Clearing or expiry observes R16/R17 and the approved active clearing restriction in decision 22. [R02-BR-004–005](../requirements/R02-data-ingestion-and-parsing.md#business-rules) · [R16-FR-007](../requirements/R16-performance-and-scalability.md#functional-requirements) · [R17-BR-001 and R17-BR-006](../requirements/R17-security-and-data-privacy.md#business-rules)

Publish a new successful result only after the candidate’s dependencies and completeness have been verified. Replace the old slot in one logical transition and release its ownership safely. A failed attempt leaves the previous success available if resources permit. Shared immutable input/working references and sufficient result-owned columnar evidence are candidate mechanisms. Validate memory thresholds, eviction implementation, access completeness and cleanup safety. [Decision 21](../requirements/open-decisions.md#resolved-decisions) · [Session retention](session-and-state-management.md#latest-result-retention)

## Result query and consumption

- **Dashboard.** Read the stored execution overview, counts, metrics, quality, column statistics and verdict by result ID. The dashboard prepares an execution-scoped investigation intent containing the execution ID, mode, outcome or comparison scope, and optional included mapping identity. The investigation view resolves the intent against the retained result in the owning session. This navigation leaves the stored summary intact.
- **Investigation.** Select a mode-appropriate relation, apply filters and search to its complete relevant population, sort, and then slice the requested page. Resolve values, differences and explanations from pinned source and working evidence. Preserve original locators, both partners for a pair, and all required contributors for group views.

The [investigation query](../../src/diffiq/services/investigation_queries.py) binds typed filters and sort to the execution independently of page offset. It sorts stable references before loading value and explanation detail. Exact numeric range and magnitude operations use a bounded integer columnar path or a work-limited exact rational path over the selected column. Detail uses the stored primary cell code and derives arithmetic and explanations from the pinned operands and effective rules. List and detail requests are capped at 100 rows or fields and 256 KiB of display evidence. Long original and signature values also support bounded character windows. The result service authorizes each request against the session's retained result slot.

The [paired projections](../../src/diffiq/services/investigation_pairs.py) scan stored codes in bounded slices and hydrate selected pair and mapping references with original and prepared previews. The [original and group projections](../../src/diffiq/services/investigation_originals.py) preserve genuine one-sided records, attributed occurrence contributors, duplicate-resolution counts and deduplication membership. The diagnostic projection counts each side/original/column once and separately counts distinct affected originals. Full field and comparison evidence, execution metadata and character windows are separate authorized reads. Page responses carry the typed scope, matching total and displayed range. Retrieve execution and mapping metrics independently from the same retained result. The approved section layout and interaction rules are described in [R13](../requirements/R13-detailed-mismatch-analysis.md).
- **Export orchestration.** Use the same result-scoped query semantics, applying mode and format scope constraints. A filtered report includes all matching records across pages. Preserve stored metrics and verdict and mandatory provenance even with custom column selections. Rendering or export failure leaves the result untouched. Report generation time is distinct from execution time.

[R12-BR-008](../requirements/R12-results-dashboard.md#business-rules) · [R13-BR-003–006](../requirements/R13-detailed-mismatch-analysis.md#business-rules) · [R14-BR-001–005](../requirements/R14-report-generation-and-export.md#business-rules)

## Worked verification cases

| Approved case | Check across components |
| --- | --- |
| [Overlapping conversion errors](../requirements/R11-reconciliation-engine.md#stage-based-outcomes-with-overlapping-conversion-errors) | Original counts 5/3, eligible counts 4/3. Two exact pairs plus one retained conversion-error pair produce 3 compared pairs and 4 overall units including the source-only record. Overall is 50%, paired rate is 66.67%, and original source coverage is 40%. Invalid-key and side-only outcomes retain their secondary errors. The retained pair adds neither a mismatch nor a quality exclusion. Strict fails. |
| [Unresolved duplicate residuals](../requirements/R11-reconciliation-engine.md#unresolved-duplicate-residuals) | The ambiguous two-by-two group yields four excluded `DUPLICATE_UNRESOLVED` records and a secondary conversion diagnostic, without arbitrary pairing. The exact pair in the other group yields 100% agreement among eligible originals. Strict fails on the unresolved issue. |
| [Unresolved requested deduplication](../requirements/R11-reconciliation-engine.md#unresolved-deduplication-followed-by-successful-matching) | A failed ordering conversion under Report and continue retains both originals. Both later match exactly, and no reconciliation duplicate outcome is inferred. Strict fails on the unresolved requested operation. |
| [Exact-first keyless occurrence attribution](../requirements/R11-reconciliation-engine.md#exact-first-keyless-occurrence-attribution) | Attribute `S2/T1` as exact before `S1/T2` as rule-based in the apple group, leaving `S3` as surplus. Across groups there are one exact, two rule-based and three surplus units (two source and one target). Overall is 3/6 = 50%, with source coverage 3/5 and target coverage 3/4. Paired rates and ordinary cell outcomes are inapplicable. |
| [Independent rounding and tolerance](../requirements/R10-comparison-rules-and-tolerances.md#independent-rounding-and-absolute-tolerance) | For 100.004 vs 100.013, two-decimal rounded equality fails and the unrounded normalized difference is 0.009. Tolerance 0.009 passes and 0.005 fails. For 100.001 vs 100.002, rounded equality supplies the sole rounded status even if tolerance would also pass. |
| [Empty comparison population](../requirements/R11-reconciliation-engine.md#empty-comparison-population) | Undefined overall rate displays as `N/A` and blocks Strict `PASS`. A defined zero rate remains distinguishable. Decision 26 applies to valid zero-record inputs in every mode. Successful runs have `SUCCESS_WITH_WARNINGS`, with Strict `FAIL` and Informational `NOT_EVALUATED`. Use actual denominators and preserve the existing metric states. |

Publication checks enforce unique, complete accountability, stable version-bound original references, eligibility consistency and mutually exclusive matched and unmatched participation. Consumer checks compare each displayed or exported scope to the authoritative result, including contributor traceability and independent counts. A failed preparation check produces `VALIDATION_FAILED` with diagnostics and no successful publication. [R11 acceptance criteria](../requirements/R11-reconciliation-engine.md#acceptance-criteria) · [R14 acceptance criteria](../requirements/R14-report-generation-and-export.md#acceptance-criteria)

## Excel error diagnostics and metric eligibility

Decision 38 extends the existing CONVERSION_ERROR outcome for established pairs where applicable continuation allows comparison. Retained Excel-error pairs stay in existing eligible, compared and overall denominators. Do not add a new outcome or count an error as a match. Retain EXCEL_CELL_ERROR, original typed code and cell location separately. Invalid keys and signature failures retain existing eligibility, side-only records retain their primary outcome and excluded-only errors do not independently fail Strict. Dashboard and exports use authoritative counts and verdicts with the original provenance.
