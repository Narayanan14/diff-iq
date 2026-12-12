# Reconciliation engine design

The headless core runs a deterministic pipeline over two pinned dataset versions and an immutable effective configuration. Application orchestration owns admission, execution status, session resources and publication. Core stages exchange columnar data, references and typed evidence. Display ordering, execution timestamps and IDs are separate from deterministic outcome semantics. [Data model and contracts](data-model-and-contracts.md) · [R11-FR-001–011](../requirements/R11-reconciliation-engine.md#functional-requirements)

## Processing pipeline

```mermaid
flowchart TD
    A[Pin inputs and effective configuration] --> B[Preliminary validation]
    B -->|Known blocker| H[Reject initiation]
    B -->|Preliminary checks pass| C[Normalize, validate and prepare]
    C -->|Blocking validation issue| F[Validation failed]
    C -->|Preparation checks pass| M[Mode-specific matching]
    M --> V[Applicable cell evaluation and original classification]
    V --> D[Aggregate diagnostics and metrics]
    D --> E[Evaluate acceptance]
    E --> P[Publish complete result]
```

The review workflow can run preliminary checks ahead of the run attempt. Admission confirms they apply to the pinned input and settings and rechecks them as needed. Pending data-dependent checks allow user-initiated preparation after all preliminary gates pass. Configuration compatibility is pending while required evidence is missing and is only compatible after applicable checks succeed. [R15-FR-008](../requirements/R15-configuration-persistence.md#functional-requirements)

| Stage | Inputs and outputs | Applicability, failure and invariants |
| --- | --- | --- |
| Effective snapshot | Active source/target version references and draft settings → immutable effective configuration and pinned run inputs. | Shared. Resolve explicit overrides and validate compatibility constraints. Failed capture or structural validation blocks initiation. Application orchestration prevents edits affecting the active run and keeps the snapshot immutable. |
| Preliminary validation | Pinned inputs, schema evidence and config → check results with known blockers, warnings and pending preparation checks. | Shared, with mode-specific requirements. Check ingestion readiness, mappings and exclusions, supported settings, key selections as required, acceptance criteria configuration, known incompatibilities and preliminary capacity. Any known blocker prevents initiation. |
| Normalization | Original values and explicit rules → typed working columns, original-versus-derived null evidence, conversion failure evidence and original references. | Shared where applicable. Keep originals unchanged. Capture failed conversions separately from valid nulls. |
| Conversion validation | Working data and failures → role-specific evidence and approved failure treatment. | Shared. Strict blocking rejects configured conversion failures. Report and continue preserves evidence and defers final record disposition to the appropriate stage. |
| Strict schema compatibility | Mappings, exclusions, schema evidence and actual conversions → completed applicable compatibility checks. | A required conversion must succeed even under Report and continue. Known structural incompatibilities are blocked at preliminary validation. |
| Deduplication input validation | Per-side policy plus original and working inputs → validated keys/order values and diagnostics for affected groups. | Each side independently, when enabled. No removal precedes validation. Apply blocking policy or preserve affected originals under R08. |
| Optional deduplication | Validated deduplication inputs → retained working identities, removed identities and audit. | All modes can opt in. Exact-record deduplication uses original values and key-based deduplication uses applicable normalized keys. Respect configured ordering direction, null order and tie policy. Keep unresolved groups when policy permits continuation. |
| Final reconciliation key validation | Post-deduplication records and selected mappings → normalized keys and invalid-key or failed-key evidence. | Key-based only. Detect null components, failed conversions and normalization-induced collisions. A failed key component is distinct from an ordinary invalid/null key. |
| Invalid key handling | Key evidence and policies → eligible candidates, primary exclusion candidates, or preparation blocker. | Key-based only. Null keys never match. Under Report and continue, an unusable converted key yields conversion exclusion. Other invalid keys follow the configured R07 policy. |
| Remaining duplicate key handling | Valid keys and duplicate policy → unique candidates, identical-first groups, exclusions or blocker. | Key-based only. Apply Strict or Exclude and report at the gate. Hand identical-first groups to the strategy for occurrence and residual decisions. |
| Matching | Prepared candidates and effective mode rules → `MatchingResult`. | All mandatory preparation checks have passed. The selected strategy determines paired or occurrence evidence, side-only participation and residual diagnostics. Keyless only admits valid signatures. |
| Applicable value comparison | Established pairs, ordinary comparison mappings, working values and status → applicable cell outcomes and rule evidence. | Key-based and row-position only. Keep established ordinary-error pairs and evaluate other applicable cells. Excluded comparison columns contribute no ordinary cell statistics. |
| Primary classification | Original population plus preparation dispositions, matching and comparison evidence → one primary outcome per original on each side, with eligibility and unit associations. | Shared. The governing stage determines the disposition. Reject incomplete or contradictory accounting before publication. |
| Secondary diagnostic aggregation | Stage evidence and final dispositions → linked diagnostic occurrences, distinct affected records and group information. | Shared. Overlapping issues leave the primary population intact. Preserve unresolved deduplication even if every retained record matches. |
| Metrics | Primary outcomes, unit relations, cell outcomes, quality and preprocessing evidence → authoritative counts and rates with applicability. | Shared, with mode-specific measures. Use canonical units, distinguish undefined from zero, and apply Decision 64 for column rates. |
| Acceptance | Effective acceptance settings and authoritative metric, quality and applicability evidence → verdict and criterion evaluations. | Shared. No mutation of metrics or rerun of matching. Verdict is independent of execution status. |
| Publication | Complete verified result candidate and terminal execution metadata → authoritative session result. | Application publishes only completed result data with its pinned provenance. Failure responses carry execution status and diagnostics via a separate path. |

A blocking data-dependent validation issue through preparation ends the attempt as `VALIDATION_FAILED` before matching and successful result publication. Execution failures, including applicable timeouts, use `FAILED`. Safe cancellation, when supported, uses `CANCELLED`. Completed statuses are `SUCCESS` and `SUCCESS_WITH_WARNINGS`. Decision 63 defines actionable warnings and separates them from ordinary outcomes and informational evidence. Decision 62 blocks preserved typed Excel errors in active ordinary comparison columns during Strict conversion validation even without explicit conversion. Report actual progress and affected checks independently of success or acceptance. [R11 validation gates](../requirements/R11-reconciliation-engine.md#preliminary-and-data-dependent-gates) · [R16](../requirements/R16-performance-and-scalability.md)

## Deduplication preview

Expose a separate application operation that invokes the applicable normalization, conversion and deduplication preparation logic for previewing selected settings. Return prospective affected groups, retained and removed original IDs, unresolved groups and diagnostics. Preserve originals and leave execution results untouched. Preview completion grants no reconciliation status or proof that all execution checks passed. Invalidate the preview when either relevant dataset version or a setting used by that preview changes. Execution revalidates its own preparation unless a later design establishes verified reuse for identical inputs and applicable settings. Physical caching, keys, invalidation implementation and capacity remain open. [R08-FR-003](../requirements/R08-duplicate-handling.md#functional-requirements) · [R11-FR-003](../requirements/R11-reconciliation-engine.md#functional-requirements)

## Matching strategies

A strategy receives the prepared source and target candidates, original lineage and mode-applicable resolved settings. It returns paired or occurrence evidence plus the applicable side dispositions and diagnostics. It accounts for candidates it consumes once per original and carries references back to the pinned data. Classifier and metrics stages consume that contract in all modes.

### Key-based strategy

Core key analysis supplies read-only recommendation and validation evidence through the application validation service. Evaluate valid mapped candidates on both sides for uniqueness, nulls, duplicates, compatibility and suitable composites. The UI presents recommendations for explicit user selection. [Decision 49](../requirements/open-decisions.md#decision-49--original-and-prepared-key-diagnostics) defines R07 original diagnostics separately from prepared-key evidence. Ranking and search bounds are engineering choices. [R07-FR-002–003 and R07-AC-002–003](../requirements/R07-key-selection-and-validation.md)

- Match normalized single or composite keys by exact equality. Any null component makes a composite key invalid. Under Report and continue, an original with any failed key component is excluded as a conversion error. Use full outer matching semantics for valid unique keys and emit eligible source-only and target-only records.
- After applicable deduplication and revalidation, Strict residual-duplicate handling blocks on duplicates. Exclude and report excludes every occurrence of a key duplicated on either side, including an opposite-side singleton. Preserve group membership and primary exclusion evidence. Ordinary comparison exclusions leave valid selected key roles intact.
- Match identical records first uses exact equality of applicable normalized comparison values within each affected key group. Count shared occurrences with multiplicity and remove only those occurrences from the candidate lists. Failed ordinary conversions cannot provide initial identical values. Initial matching and key equality use neither comparison rounding nor tolerances.
- After the initial matches, pair a single residual on each side for ordinary comparison. Emit one-sided residuals as side-only. When both sides remain and reliable pairing is ambiguous, mark the residual group unresolved and exclude those originals without arbitrary pairing. Preserve any ordinary conversion failure as secondary when an unresolved or excluded group supplies the primary disposition. Apply Decision 53 for initial null semantics. Physical occurrence attribution remains an implementation concern.

[R07 business rules](../requirements/R07-key-selection-and-validation.md#business-rules) · [R08 duplicate policies](../requirements/R08-duplicate-handling.md#business-rules) · [R11-FR-004](../requirements/R11-reconciliation-engine.md#functional-requirements)

### Row-position strategy

Align by eligible ingested order after applicable preprocessing. Keep original references and separate the working alignment position from the original locator. Report and continue retains a position even when an ordinary comparison value has failed conversion, preserving its established pair and the position of all later rows. Emit eligible trailing records as side-only, with ordinary conversion failures secondary if applicable. Deduplication remains off by default and changes alignment only when applicable preprocessing changes participation. Warn where alignment may change. Reconciliation keys and duplicate reconciliation key policies are inapplicable. [R04-FR-003–004](../requirements/R04-comparison-modes.md#functional-requirements) · [R11-FR-005](../requirements/R11-reconciliation-engine.md#functional-requirements)

### Keyless multiset strategy

Build equality groups from selected mapped comparison values after applicable normalization and deterministic rounding. Require null equality and group valid normalized nulls. Failed conversions that prevent valid signatures create original-side conversion exclusions under Report and continue. If a signature uses hashes to group candidates, verify actual equality before counting matches. Preserve the selected typed values or equivalent equality evidence.

Within each equality group, attribute identical original selected-value occurrences first, preserving multiplicity and null provenance. Attribute remaining matching occurrences in the group as rule-based, then emit net surplus on each side. Use stable original-record order to choose among equally suitable contributors. Original order can change contributor assignment in a tie while aggregate occurrence counts remain order-independent for the same eligible multiset. Keep contributor IDs and per-side outcomes. These are occurrence results without business identity, ordinary mismatched pairs or cell-level mismatch outcomes. Numeric and temporal tolerances are prohibited. [R04-BR-003–004](../requirements/R04-comparison-modes.md#business-rules) · [R11 exact-first fixture](../requirements/R11-reconciliation-engine.md#exact-first-keyless-occurrence-attribution)

## Normalization and comparison boundaries

| Component | Contract |
| --- | --- |
| String normalization | Apply only configured transformations to selected working values. Keep source values and the evidence needed to explain equality. |
| Numeric, date/time and Boolean conversion | Use configured target types and applicable formats or tokens. Require explicit formats for ambiguous dates. Produce a working value or failure with expected type and reason. Numeric operations must be decimal-safe. |
| Null handling | Preserve actual original nulls, nulls produced by configured normalization and conversion failures as distinct concepts. Apply configured null equality where permitted. |
| Rule resolution | Resolve effective settings by applicable column or mapping and validate type and mode constraints before comparison. |
| Exact and normalized comparison | For valid non-null values detect original exact equality, then configured normalized equality. Use null handling before ordinary equality and conversion-error handling before null handling. |
| Numeric comparison | After exact and normalized equality, evaluate rounded equality. If unsuccessful, compare unrounded normalized operands by configured absolute and relative tolerances, including ANY/ALL. Compute numeric differences from the same unrounded operands, with absolute source value as relative denominator and the approved zero-source behavior. Preserve rounded values separately for explanation. |
| Temporal comparison | Apply supported configured temporal tolerance to compatible normalized paired values and record the applicable units and difference. |

The first applicable successful equality rule supplies one cell outcome. Otherwise ordinary inequality yields `VALUE_MISMATCH`. Null-versus-non-null, or null-to-null when null equality is disabled, yields `NULL_MISMATCH`. Valid null equality yields `NULL_MATCH`. Original null equality can preserve record-level exactness, while normalization-induced null equality contributes to a rule-based record match. Decisions 54–58 define normalization ordering and numeric and temporal conversion semantics. Decisions 59–61 define R10 rounding, temporal comparison and threshold domains. Physical storage remains an implementation concern. [R09](../requirements/R09-data-normalization.md) · [R10 business rules](../requirements/R10-comparison-rules-and-tolerances.md#business-rules) · [R13 difference formulas](../requirements/R13-detailed-mismatch-analysis.md#business-rules)

## Classification and eligibility

| Governing disposition | Primary outcome and participation |
| --- | --- |
| Intentional deduplication removes an original | `DEDUPLICATED`. Outside eligibility, with audit and original references. |
| Matching key conversion or signature construction fails | `CONVERSION_ERROR` exclusion when proceeding under Report and continue. Outside eligibility, without a partner. |
| Invalid key excluded under policy | `INVALID_KEY`. Outside eligibility. An ordinary comparison failure stays secondary. |
| Duplicate policy excludes a key group or identical-first leaves ambiguous residuals | `DUPLICATE_EXCLUDED` or `DUPLICATE_UNRESOLVED` as applicable. Outside eligibility. Overlapping ordinary failures stay secondary. |
| Conclusive unmatched record or keyless surplus | `SOURCE_ONLY` or `TARGET_ONLY`. Eligible. An ordinary comparison failure on an unmatched record stays secondary. |
| Established pair | Eligible, with pair precedence `CONVERSION_ERROR`, `MISMATCH`, `MATCH_WITH_RULES`, `EXACT_MATCH`. Each member gets that primary outcome. Keep other evaluated cell outcomes when a cell conversion fails. |
| Matched keyless occurrence contributor | Eligible `EXACT_MATCH` or `MATCH_WITH_RULES` per attribution. |
| Unresolved requested deduplication | Quality diagnostic. Preserved records receive their actual reconciliation dispositions independently. The unresolved operation blocks Strict acceptance. |

For a completed run, join dispositions to original identities and verify complete, unique coverage per side, eligibility consistency and disjoint matched and unmatched sets. Associated diagnostic occurrences and distinct affected-original counts use separate aggregations. [R11 eligibility and accountability](../requirements/R11-reconciliation-engine.md#eligibility-and-original-accountability)

## Acceptance evaluation

M-07 is addressed for the acceptance handoff. The core results layer owns the evaluator. The engine invokes it after authoritative metrics and quality outcomes are available and before result publication. It receives the immutable `AcceptanceConfig`, mode-specific applicability and canonical count/rate evidence, and applicable quality evidence, including unresolved deduplication. It returns a read-only verdict with the applicable criteria, expected and actual values, and criterion outcomes for storage with the result. The evaluator requires no UI or matching access.

| Acceptance mode | Evaluation |
| --- | --- |
| Informational (default) | Store `NOT_EVALUATED` and the selected mode. |
| Strict | Require defined mathematical 100% overall agreement and zero applicable discrepancies, conversion errors affecting reconciliation, quality exclusions and unresolved applicable issues, including unresolved requested deduplication. Apply occurrence semantics in keyless mode. Approved rule-based matches, explicit exclusions, resolved inferred differences and valid intentional deduplication may coexist with `PASS`. |
| Configurable | Evaluate supported thresholds for minimum overall rate, maximum mismatched pairs and maximum side-only counts, with Boolean permission for data quality exclusions. Explicitly identify inapplicable and undefined evidence. Apply Decision 64. Preserve and report each outcome. Undefined configured applicable criteria fail. Omitted and inapplicable criteria are excluded from the conjunction. A satisfied quality guard with no applicable numeric threshold yields `NOT_EVALUATED`. |

Strict acceptance is separate from Strict validation policies. Successful execution can produce acceptance `FAIL`. Validation or runtime failure returns execution diagnostics without publishing a completed result. Any future reevaluation preserves the original stored verdict. [R12-FR-008 and R12-BR-003–006](../requirements/R12-results-dashboard.md) · [Audit findings](README.md#deferred-audit-findings)

## Physical implementation considerations

Evaluate Polars expressions for per-column rules, joins over validated composite keys, stable eligible-position alignment, and group-by aggregation over occurrence equality groups. Group-by and join operations can grow with skew and key multiplicity. Apply duplicate policies before ordinary matching to avoid ambiguous Cartesian expansion. Batch cell evaluations by columns or compatible rule sets and retain compact outcomes and targeted evidence. Verify stable original ordering explicitly for attribution and keep hashing optional. Physical signatures, encoding and resource budgets require representative validation. [R16](../requirements/R16-performance-and-scalability.md) · [Worked verification cases](result-and-metrics-design.md#worked-verification-cases)

## Preserved Excel errors at validation and matching

Under decision 38, ingestion opt-in to preserve Excel errors does not bypass strict preparation. Route errors by operation or column role under established policies. A reconciliation key uses invalid-key treatment, a keyless comparison value uses signature-failure treatment and applicable non-key paired failures use CONVERSION_ERROR when continuation is permitted. Never use an actual Excel error as identical-first match evidence or make it match through rules. Keep side-only primary outcomes and applicable exclusion/duplicate precedence, with EXCEL_CELL_ERROR as separate diagnostic evidence. An excluded-only value is quality information. Apply [Decisions 50–53](../requirements/open-decisions.md#r08-product-decision-resolution) for independent roles, typed errors, missing deduplication keys and identical-first null equality.

## R08 foundation handoff

[Deduplication preparation](../../src/diffiq/domain/deduplication.py) returns a version-bound audit with prospective original survivor IDs, group references, reasons and role diagnostics. It deterministically orders admitted original inputs. R09 can supply exact key operands and typed ordering ranks with separate role failure masks through the working-operand contract, aligned on original record IDs. Exact-record grouping always uses original values. Mixed incompatible native ordering domains require explicit typed preparation. R11 revalidates against its pinned inputs before consuming survivor IDs, owns prepared reconciliation-key evidence and applies residual policies. A blocked preview cannot supply a working population.

## R09 typed preparation foundation

[Normalization settings](../../src/diffiq/domain/normalization.py) implement the approved cascade and operation order. Unicode transformations use Python 3.12 Unicode operations. Whitespace means Python's Unicode whitespace set as recognized by `str.isspace`, `str.strip` and the Unicode regex whitespace class. Empty and whitespace-only null rules classify the original text separately. Literal token rules select original or transformed matching, and transformed tokens use the same configured transforms as values.

[Conversion kernels](../../src/diffiq/domain/normalization_values.py) store exact numeric values as typed canonical decimal text without applying rounding. Numeric text is limited to 256 characters and exponents to magnitude 128. The exact domain allows up to 38 significant digits, decimal scale 38 and up to 38 integer digits. Trailing zeros can be removed only losslessly. Automatic temporal parsing supports ISO dates, local or offset-bearing ISO datetimes, and unambiguous slash dates in day-first or month-first order. It records observed formats and permits mixed unambiguous inputs. Explicit numeric-directive formats are bounded and never fall back. Temporal lexemes are limited to 128 characters. Normalize IANA timezones with Python zoneinfo using the locked tzdata database consistently across hosts. Datetime values distinguish local time and instants. Accept only lossless precision through microseconds, including ISO suffix zeros. Interpret native Excel date and datetime data using the ingested epoch.

[Prepared evidence](../../src/diffiq/domain/normalization_prepare.py) is columnar and version-bound. It preserves original IDs, typed values and exact equality encodings, distinct cell states, reasons, effective rules and temporal format evidence. When an active column needs evidence and its effective rules leave values unchanged, Polars projects the same typed fields, nulls and Excel-error states from the original values. Original and normalized equality tokens can share a buffer in this path. Effective transformations continue through the exact kernels. [R08 projections](../../src/diffiq/domain/normalization_operands.py) derive exact key tokens and deterministic typed order ranks. Strict compatibility checks run across required columns before optional removals. Preview evidence remains prospective. R10 owns comparison with unrounded operands, and R11 owns final reconciliation-key validation, disposition and publication.

## R10 comparison foundation

[Semantic operands](../../src/diffiq/domain/comparison_operands.py) adapt native Excel/calendar values and explicitly prepared R09 values to shared typed domains. They retain original equality and null/error provenance. Paired [rule evaluation](../../src/diffiq/domain/comparison_evaluation.py) uses exact rational arithmetic and derives rounded operands separately. It preserves exact differences and relative ratio evidence, including when a decimal display would repeat. Temporal metrics use calendar ordinals for Date, wall-clock microseconds for local Datetime and UTC elapsed microseconds for instants. Native numeric comparison work accepts lexical length and exponent magnitude up to 400. Derived arithmetic has wider precision than R09's input domain. Threshold syntax and scale enforce Decisions 59–61. No floating-point inputs or approximate comparisons enter the exact calculation.

Rule evaluation consumes established pairs. The setup probe evaluates only the two explicitly selected original rows in a current mapped pair after bounded R09 preparation of the selected columns. Key equality, identical-first values and deterministic keyless signature inputs have independent APIs. R11 owns pairing, record outcomes, final key eligibility, and authoritative evidence publication.

## R11 admission and preparation foundation

Use [ComparisonSetup](../../src/diffiq/services/comparison_setup.py) to admit the current settings and parsed versions. Admission reserves one preparation slot and pins the originals, schema, effective mapping, active key and rule bindings, and pending validation. A conservative two-input work check bounds the preparation scope. Applied settings revisions and current dataset object identity fence stale work. Headless-only calls release the slot at handoff or failure. Explicit application execution keeps the same slot through publication.

[Preparation](../../src/diffiq/domain/reconciliation_preparation.py) uses R09 typed evidence and R08 side-local deduplication. It applies Decisions 62–63, evaluates required Strict conversion before deduplication, validates actual surviving domains and derives exact typed reconciliation-key tokens. Each side returns the ordered audit and one preparation disposition per original. Key and signature failure dispositions are internal subtypes of CONVERSION_ERROR. Conclusive default duplicate exclusions retain their typed key membership on both sides. Identical-first groups and established-pair or occurrence classifications remain for matching. Data and attempt errors are separate from completed execution statuses. See [scoped verification](../requirements/traceability-matrix.md#r11-admission-and-preparation-evidence).

[Preparation work estimates](performance-and-scalability-design.md#reconciliation-work-estimates) distinguish unchanged evidence from effective transformations, include deduplication and mode-specific work, and retain a separate component-cell cap. The inner guard applies the same column estimate before it prepares the columns requested by its own caller.

## R11 headless matching and results

[Paired matching](../../src/diffiq/domain/paired_matching.py) joins exact typed reconciliation keys or aligns the prepared positions in surviving order. For affected keyed groups it joins exact normalized comparison tuples with an occurrence ordinal before evaluating unambiguous singleton residuals. The matching joins never pair multiple candidate members arbitrarily. The R10 evaluator supplies compact cell codes and pair precedence. Pair evidence includes original positions and record identifiers. A selected cell can reconstruct rule detail from pinned operands and check it against the stored outcome.

[Keyless matching](../../src/diffiq/domain/keyless_matching.py) compares full typed tuples after effective rounding. Original tuple multiplicities determine exact contributors first, then remaining equivalent occurrences are attributed in original order. Group counts and record references retain contribution and surplus without pair or cell relations.

[The headless result](../../src/diffiq/domain/reconciliation.py) retains the execution plan, source and target record ledgers, preparation evidence, mode-specific evidence, raw population and outcome counts, and Decision 63 status. Unsuccessful attempts expose diagnostics separately. [Application execution](../../src/diffiq/services/comparison_setup.py) keeps one attempt slot through matching and publication. The final transaction checks the same plan, pinned versions and effective revision, validates complete lineage and mode evidence, then swaps the owning session’s retained pointer. [Read contracts](../../src/diffiq/services/reconciliation_results.py) serve metadata, counts and bounded evidence pages against the selected execution ID. Decision 64 resolves the production metrics and configurable acceptance gate. The results core derives exact rates, column distributions and stage-aware quality and schema aggregates, then evaluates the pinned acceptance settings before publication. The application publishes the summary with its result and accounts for its retained size. An unapplied acceptance draft blocks a new run while the previous result retains its freshness.
