# R11 — Reconciliation Engine

## Approval status

Approved. Implementation is In Progress. The implementation includes headless reconciliation, explicit application execution and atomic publication of the latest successful result. [Scoped acceptance evidence](traceability-matrix.md#r11-application-and-lifecycle-evidence) distinguishes verified behavior from gated metrics, acceptance and downstream consumer verification.

## Objective

Provide a deterministic, configurable, source-independent engine that executes approved comparison rules and produces accurate, explainable, traceable results.

## Scope

Process ingested datasets and an effective configuration through validation, matching, classification, metrics and final result generation. R12 defines acceptance criteria evaluation and presentation, and R12–R14 consume the authoritative result.

## Functional requirements

- **R11-FR-001** — Configuration validation and snapshot. Validate that both inputs have been successfully ingested. Validate mode, schema policy, mappings and exclusions, applicable reconciliation keys, deduplication, normalization, comparison rules and tolerances, mode restrictions, acceptance criteria configuration, and applicable resource limits. Capture the effective execution configuration as an immutable logical snapshot. Separate preliminary configuration validation from data-dependent validation. Expose pending data-dependent checks and allow user-initiated preparation once all preliminary gates pass. Block a new reconciliation while parsing drafts remain unapplied, or after failed or stale ingestion for the selected applied version. Validate current versions on both sides.
- **R11-FR-002** — Conversion processing. Apply R09 conversion validation and the configured failure policy. Under Strict blocking, prevent successful reconciliation when configured conversions fail, provide actionable diagnostics, and preserve original values. Under Report and continue, record affected records and columns, originals, and failure reasons, and continue with remaining valid data while retaining original accountability. Include the expected data type in conversion diagnostics. Apply the mode and column-role rules under R11-BR-003.
- **R11-FR-003** — Deduplication and key processing. Apply independent source and target deduplication configurations. Preserve deduplication audit data. Validate keys after applicable normalization and deduplication, identify normalization-induced collisions, and apply the configured invalid-key and remaining duplicate-key policies under R07 and R08. Under Report and continue, records with failed deduplication key conversions remain available for subsequent reconciliation. Failed ordering conversions leave the affected deduplication group unresolved with its records and diagnostics intact. Continue applicable reconciliation validation and duplicate handling without automatically classifying such a group as an unresolved reconciliation duplicate. A separate deduplication preview is available before execution under R08. Validate preparation during execution or safely reuse it only where its validity can be established.
- **R11-FR-004** — Key-based matching. Use exact equality of valid normalized single or composite reconciliation keys, independent of input order. Apply duplicate-key policies before or as part of matching and report source-only and target-only records.
- **R11-FR-005** — Row-position matching. Match by eligible ingested position after applicable preprocessing, preserving original references. Identify trailing unpaired records on each side. Warn when preprocessing changes or may change positional alignment. Reconciliation keys are unnecessary in this mode. With Report and continue, retain eligible positional alignment for ordinary comparison conversion errors and retain the corresponding pair where present. Later pairs keep their alignment. Intentional deduplication still follows R08.
- **R11-FR-006** — Keyless occurrence matching. Match eligible multisets by deterministic equality of selected comparison values after applicable normalization and rounding. Preserve occurrence counts, classify excess occurrences on the correct side, and retain access to contributing original records. Require null-to-null equality for keyless comparison. Reject settings that disable it without overriding them, and use valid normalized nulls deterministically in occurrence groups. Within a signature group, match identical original selected values with multiplicity first, preserving null provenance. Match remaining occurrences sharing the signature as `MATCH_WITH_RULES` and classify the rest as side-specific surplus. Attribute equally suitable occurrences by deterministic original-record order, without implying business identity or changing aggregate counts.
- **R11-FR-007** — Cell outcomes and explanations. For applicable paired comparison columns, produce and explain cell outcomes `EXACT_MATCH`, `NORMALIZED_MATCH`, `ROUNDED_MATCH`, `TOLERANCE_MATCH`, `NULL_MATCH`, `VALUE_MISMATCH`, `NULL_MISMATCH`, and `CONVERSION_ERROR`. Preserve or derive the values, rule, settings, and differences required to explain each outcome under R10.
- **R11-FR-008** — Record classifications. Support primary outcome categories `EXACT_MATCH`, `MATCH_WITH_RULES`, `MISMATCH`, `SOURCE_ONLY`, `TARGET_ONLY`, `INVALID_KEY`, `DUPLICATE_EXCLUDED`, `DUPLICATE_UNRESOLVED`, `CONVERSION_ERROR`, and `DEDUPLICATED`. Retain underlying applicable cell outcomes and relevant secondary issues.
- **R11-FR-009** — Reconciliation metrics. Produce original and eligible counts for each side, compared pairs and mismatched pairs where applicable, exact matches, matches through rules, source-only and target-only records or occurrences, intentional deduplication counts, data quality exclusion counts, conversion error counts, and unresolved duplicate counts. Apply the formulas under R11-BR-007. Report retained conversion-error pairs and records excluded because their matching key or signature cannot be constructed as separate counts. Report secondary diagnostic occurrences separately from distinct affected-record counts. Compute applicable keyless coverage and exact and rule-based occurrence counts under the metric rules below.
- **R11-FR-010** — Execution status. Support `SUCCESS`, `SUCCESS_WITH_WARNINGS`, `VALIDATION_FAILED`, and `FAILED`. Support `CANCELLED` if safe cancellation is supported.
- **R11-FR-011** — Authoritative execution result. Provide or retain access to execution ID and status, start time and duration, dataset metadata, effective configuration snapshot, original and working references, schema results, mappings and key configuration, record and applicable cell outcomes, column comparison statistics, data quality issues, deduplication audit, reconciliation metrics, acceptance evaluation, and diagnostics. Provide the underlying criteria and verdict for R12 acceptance independently of engine status. Retain metadata and original associations needed for R14 detailed record, cell, duplicate-group and occurrence-group export traceability. Supply original occurrence attribution, primary outcomes, eligibility context, and secondary diagnostics to investigation, export and applicable acceptance evaluation. Bind the completed result to its own immutable effective settings, input versions and original references. Resolve associated values against those versions throughout retention.

### Non-functional requirements

- **R11-NFR-001** — Determinism. Identical inputs and configuration produce deterministic reconciliation results.
- **R11-NFR-002** — Presentation independence. Keep source-independent reconciliation logic separate from the presentation layer so it can run without a dashboard, investigation view, or exporter.

## Configuration and defaults

Conversion failure policy defaults to Strict blocking under R09. Optional deduplication is disabled by default. When configured, deduplication follows R08, including `NULLS LAST` independently of direction and leaving ordering ties unresolved by default.

## Business rules

- **R11-BR-001** — Working data and original lineage. Keep original ingested records unchanged. Process working representations, maintain stable record identifiers, and preserve original references for every outcome. Records must not be silently discarded.
- **R11-BR-002** — Stage dependencies and validation gates. Follow the logical sequence in the validation section. Validate deduplication keys and ordering values before removal. Exact-record deduplication uses original record values and key-based deduplication uses applicable normalized key values. Invalid deduplication keys or ordering values must never silently cause removal. Under Strict schema validation, a type incompatibility requiring configured conversion remains unresolved until that conversion succeeds. Block on known preliminary errors. Mark checks requiring actual preparation as pending, without treating them as passed or failed. After initiation, finish mandatory data-dependent validation before matching. Blocking failure in that gate produces `VALIDATION_FAILED`, prevents matching, and prevents successful publication. Report and continue cannot satisfy Strict schema when a required explicit conversion fails.
- **R11-BR-003** — Conversion handling by column role. Under Report and continue, retain established pairs when an ordinary comparison conversion fails. Mark the affected cells and pair as `CONVERSION_ERROR`, retaining other applicable cell outcomes and original values, expected types and failure reasons. For failed reconciliation key components or conversion failures that prevent a deterministic keyless signature, exclude the affected record from matching as `CONVERSION_ERROR`. Account for its original side, retain its references and diagnostics, and continue matching valid records. Never match using failed or partially converted keys or signatures, and never substitute ordinary null for a failed conversion. Failed deduplication conversions follow R08. A genuine invalid key exclusion, a conclusive unmatched disposition, or an applicable duplicate exclusion or unresolved residual can remain primary when an ordinary conversion error also exists. In those cases retain the failure as a secondary diagnostic. Strict blocking still applies when configured. Apply Decisions 38 and 62 by active column role. Under Strict conversion failure policy, a preserved typed Excel error in an active ordinary comparison column blocks preparation even without an explicit conversion. Excluded-only errors do not independently block. Other active roles retain their independent policies. A preserved Excel error in a reconciliation key uses invalid-key policy. A keyless comparison value uses signature conversion-failure policy. Under applicable continuation, an established pair with a compared non-key Excel error uses the existing CONVERSION_ERROR primary outcome with reason EXCEL_CELL_ERROR. Unmatched records keep SOURCE_ONLY or TARGET_ONLY with secondary diagnostics. Excluded comparison columns provide quality information and affect reconciliation only if used by another active operation.
- **R11-BR-004** — Matching safety and mode rules. In identical-first duplicate matching, use exact normalized comparison values for initial identity and apply comparison rounding and tolerances only after unambiguous pairing, per R08. Avoid arbitrary matches in ambiguous groups. Keyless matching excludes numeric and temporal tolerances and never pairs different record values. If using signatures or hashes, verify equality before accepting a match.
- **R11-BR-005** — Paired classification precedence. For an applicable pair, use record-level precedence `CONVERSION_ERROR`, then `MISMATCH`, then `MATCH_WITH_RULES`, then `EXACT_MATCH`. A conversion error or any value or null mismatch prevents classification as an ordinary successful match. Excluded ordinary comparison columns contribute no ordinary cell-level statistics. Apply one primary cell outcome under R10. Evaluate conversion errors and null handling before ordinary equality. For valid non-null values use `EXACT_MATCH`, `NORMALIZED_MATCH`, `ROUNDED_MATCH`, then `TOLERANCE_MATCH` in precedence order. Use `VALUE_MISMATCH` when none succeeds. With null-to-null equality enabled, `NULL_MATCH` for two actual original nulls leaves an otherwise exact pair exact. `NULL_MATCH` caused by explicit normalization contributes to `MATCH_WITH_RULES` when no higher-priority outcome applies. Disabled null equality produces `NULL_MISMATCH` for null-to-null. If rounded equality fails, apply absolute and relative tolerance to unrounded normalized operands, including under ANY or ALL. Rounding must not overwrite operands for tolerance or numeric differences.
- **R11-BR-006** — Stage-based primary outcome and eligibility. Assign exactly one primary outcome per original record per dataset side. Matched records cannot also be unmatched. Deduplicated, invalid-key, duplicate-excluded, duplicate-unresolved, and conversion-error records remain accounted for. Record secondary issues separately without double-counting. Primary counts independently sum to each original ingested record count. Count each retained conversion-error pair once as a comparison unit and each member once in its own original side, with the conversion-error primary outcome. Records excluded for unusable matching keys or signatures are accounted for on their own side and have no fabricated partner. For every successfully completed execution, use the stage that establishes the record’s final disposition to select its sole primary outcome. Use the eligibility contract below. Diagnostics may overlap, do not add original records, and must be available to investigation, detailed export, and acceptance where applicable.
- **R11-BR-007** — Metric calculations and applicability. Matched records or occurrences are exact matches plus matches through rules. Apply the formulas below to the authoritative counts. Ordinary paired mismatch counts are inapplicable in keyless mode. R14 governs explicit status for metrics in the selected machine-readable report scope. Include every established conversion-error pair in compared pairs and in paired and overall match-rate denominators. Count its records in eligible source and target populations. Omit the pair from matched numerators, ordinary mismatch counts and exclusion counts. When an applicable reconciliation rate, coverage metric or column rate has a zero denominator, represent it as undefined and display `N/A`. Keep it distinguishable from a defined zero rate. Use a distinguishable machine-readable representation in structured exports. Keyless coverage uses matched occurrences and the appropriate eligible or original count for the side. Keyless paired match rate and ordinary paired mismatches are inapplicable. Paired Excel error failures remain eligible and contribute to the existing compared-pair and overall denominators without becoming matches or ordinary mismatches. Invalid keys and failed keyless signatures follow their existing eligibility rules. Preserve stage precedence and separate secondary diagnostics.
- **R11-BR-008** — Status and severity independence. Distinguish warnings from blocking errors. Blocking errors prevent execution or successful completion at the stage where detected. Apply Decision 63. Actionable nonblocking conditions produce `SUCCESS_WITH_WARNINGS`, including invalid-key exclusions, nonblocking unresolved duplicates, continued conversion failures, active preserved Excel errors, valid header-only inputs, actionable schema differences and applicable positional alignment warnings. Ordinary discrepancies, side-only outcomes, rule-based matches, successful intentional deduplication and explicit exclusions do not independently warn. A successful execution without an applicable warning is `SUCCESS`. Blocking validation yields `VALIDATION_FAILED` and technical failures yield `FAILED`. An unsuccessful attempt publishes neither a new result nor a new acceptance verdict. Execution status and acceptance verdict are independent, and failed or cancelled runs must not be presented as completed results. Provide authoritative inputs for Strict acceptance under R12. A zero comparison population cannot yield Strict `PASS`, and a successful execution may fail acceptance. Strict acceptance fails on an unresolved requested deduplication operation even when ordinary reconciliation completes successfully and all eligible records match.
- **R11-BR-009** — One result across consumers. Dashboard, investigation, and export use the same authoritative result. Filtering, pagination, and report generation do not independently recalculate reconciliation outcomes. Within an active session retain only the latest successful completed result, subject to resource limits. A new successful run replaces it. A failed run preserves the prior successful result if resources permit and reports the new attempt’s failure separately. Keep earlier execution evidence tied to its own input versions when the retained result is stale under R02 and R18.

## Validation and error handling

### Logical processing sequence

1. Preliminary configuration validation.
2. Data normalization.
3. Conversion validation.
4. Optional deduplication.
5. Final reconciliation key validation.
6. Invalid key handling.
7. Remaining duplicate reconciliation key handling.
8. Record matching.
9. Column-level value comparison where applicable.
10. Record and applicable cell outcome classification.
11. Reconciliation metric calculation.
12. Final result generation.

### Preliminary and data-dependent gates

Before enabling execution, validate source and target availability, parsing readiness, required mappings and configured keys, configuration structure, configured conversion types, mode and rule compatibility, known schema incompatibilities, and preliminary resource constraints as applicable. Check the other configuration prerequisites listed in R11-FR-001 at the first applicable stage. Known blocking issues prevent execution. Show checks requiring further preparation as pending. Pending checks alone do not prevent user-initiated preparation once preliminary validation passes.

After initiation, stages 2–7 perform applicable normalization, actual conversion validation and resolution of applicable inferred type incompatibilities, validation of deduplication inputs, optional deduplication, final reconciliation key validation, and applicable invalid-key and duplicate policy enforcement. Finish the mandatory data-dependent gate before matching. Any blocking data-dependent failure is `VALIDATION_FAILED` and prevents matching and successful result publication. Apply the Strict schema conversion condition in R05 even under Report and continue. Timeouts and other execution failures remain subject to the existing execution status rules.

A separate deduplication preview can prepare the inputs and show proposed changes without reconciling or changing originals. Invalidate it when relevant inputs or settings change. During execution, revalidate preparation or reuse it only when validity can be established.

### Eligibility and original accountability

| Primary disposition | Eligible | Matched |
| --- | --- | --- |
| `EXACT_MATCH`, `MATCH_WITH_RULES` | Yes | Yes |
| `MISMATCH`, established-pair `CONVERSION_ERROR` | Yes | No |
| `SOURCE_ONLY`, `TARGET_ONLY` | Yes | No |
| `INVALID_KEY`, failed reconciliation key or signature `CONVERSION_ERROR` | No | No |
| `DUPLICATE_EXCLUDED`, `DUPLICATE_UNRESOLVED`, `DEDUPLICATED` | No | No |

Under Report and continue, preserve ordinary comparison conversion failures as secondary diagnostics when the final disposition is invalid-key exclusion, conclusive side-only, or duplicate exclusion or unresolved residual. Distinguish the different conversion-error contexts. Preserve intentional deduplication separately from data quality exclusions. Preserve unresolved requested deduplication as its own quality issue while recording each preserved record's actual reconciliation outcome. It is independent of unresolved reconciliation duplicate groups and prevents Strict acceptance.

### Metric formulas

For the paired formulas below, `M` is the exact matched pair count plus the pair count matched through rules. `P` is the sum of `M`, ordinary mismatched pairs, and retained conversion-error pairs. For each side, the eligible count comprises `P` and that side’s unpaired eligible records. In original record accountability, count these eligible records and all outside-eligible primary outcomes once on that side, including matching-key or signature conversion exclusions. Secondary diagnostics do not change these totals.

| Metric | Calculation |
| --- | --- |
| Paired match rate | `M / compared record pairs × 100` |
| Eligible source or target coverage | `M / eligible records on the relevant side × 100` |
| Overall Unmatched Rate | `(source-only records + target-only records) / (compared record pairs + source-only records + target-only records) × 100` |
| Overall match rate | `M / (compared record pairs + source-only records + target-only records) × 100` |
| Original source or target coverage | `M / original ingested records on the relevant side × 100` |

For keyless comparison, total matched occurrences equal exact plus rule-based matched occurrences. Overall match rate is `matched occurrences / (matched occurrences + source-only occurrences + target-only occurrences) × 100`. Each side’s eligible count is matched occurrences plus its side-only surplus. Overall Unmatched Rate uses the sum of source and target surplus over matched occurrences plus that sum, multiplied by 100. Eligible and original coverage use matched occurrences divided by the relevant side’s eligible or original count, multiplied by 100. Publish original and eligible counts, separate exact and rule-based occurrence totals, side-only counts and applicable preprocessing and quality statistics. Paired match rate, ordinary mismatched pairs, cell mismatch counts, column match rates, and reconciliation key and duplicate-key statistics are inapplicable. Apply R14 to any such metric within the selected machine-readable report scope. Report separate applicable deduplication statistics. Use `N/A` when the denominator is zero. Per-column rates use all evaluated pairs for that included mapping, including conversion-error cells, under [Decision 64](open-decisions.md#decision-64--column-outcomes-and-configurable-acceptance).

Under [Decision 65](open-decisions.md#decision-65--overall-unmatched-rate), Overall Unmatched Rate uses the same overall unit denominator as the match rate. Evaluated pairs include retained conversion-error pairs. Quality exclusions and intentional deduplication are outside the denominator. A positive denominator with zero unmatched units produces a defined 0%. A zero denominator is undefined.

## Examples and edge cases

### Worked reconciliation

| Record accounting | Source | Target |
| --- | ---: | ---: |
| Original ingested records | 10,000 | 9,800 |
| Intentionally deduplicated | 100 | 50 |
| Invalid keys | 20 | 10 |
| Duplicate exclusions | 30 | 20 |
| Conversion exclusions in this example | 10 | 20 |
| Eligible records | 9,840 | 9,700 |
| Exact matched pairs | 9,000 | 9,000 |
| Pairs matched through rules | 300 | 300 |
| Mismatched pairs | 200 | 200 |
| Unpaired records on this side | 340 | 200 |

The example has 9,300 matched records per side, 9,500 compared pairs, and 10,040 overall comparison units. The eligible source tally is `9,500 + 340 = 9,840` and the eligible target tally is `9,500 + 200 = 9,700`. Adding 160 source and 100 target preprocessing removals and exclusions accounts for both original populations.

| Metric | Denominator | Result |
| --- | ---: | ---: |
| Overall match rate | 10,040 | 92.63% |
| Paired match rate | 9,500 | 97.89% |
| Eligible source coverage | 9,840 | 94.51% |
| Eligible target coverage | 9,700 | 95.88% |
| Original source coverage | 10,000 | 93.00% |
| Original target coverage | 9,800 | 94.90% |

The conversion exclusions above represent records that could not participate in matching. This example contains no retained conversion-error pairs.

### Retained conversion-error pair

| ID | Source amount | Target amount | Primary pair outcome |
| --- | --- | --- | --- |
| 101 | 100 | 100 | `EXACT_MATCH` |
| 102 | ABC | 200 | `CONVERSION_ERROR` |
| 103 | 300 | 300 | `EXACT_MATCH` |

Use ID as the key, configure Amount as Decimal, and select Report and continue. All three pairs are compared and all three records on each side are eligible. There are two exact pairs, one conversion-error pair, zero ordinary mismatched pairs, zero unmatched records, and zero conversion exclusions. Each side accounts for two exact records and one conversion-error record. Paired and overall match rates both equal `2 / 3 × 100 ≈ 66.67%`.

### Empty comparison population

Apply [decision 26](open-decisions.md#m-02-resolution) when either successfully ingested dataset has zero records, in key-based, row-position and keyless comparison. Ordinary schema, mapping, key, configuration and quality validations still apply. Existing blockers take precedence. Existing classification and eligibility rules for invalid keys, conversion errors, duplicates and deduplication remain authoritative.

| Input scenario | Outcomes | Overall match rate | Source coverage | Target coverage |
| --- | --- | --- | --- | --- |
| Populated source, empty target | Eligible source records are `SOURCE_ONLY`. Zero matches and target-only records. | 0% with a positive denominator | 0% with a positive applicable denominator | N/A |
| Empty source, populated target | Eligible target records are `TARGET_ONLY`. Zero matches and source-only records. | 0% with a positive denominator | N/A | 0% with a positive applicable denominator |
| Both empty | No comparison units. Zero matches and zero side-only records. | N/A | N/A | N/A |

Use actual eligible counts after exclusions and the approved denominator of each metric. If none of the populated side's records remain eligible, its eligible coverage and the overall match rate are undefined. Original-population coverage follows its own denominator where applicable. A zero compared-pair denominator makes paired match rate undefined in paired modes. Pair and cell metrics are inapplicable in keyless mode. Preserve the R14 metric states.

Successful execution in all three scenarios produces `SUCCESS_WITH_WARNINGS`. Under R12, Strict returns `FAIL` and Informational returns `NOT_EVALUATED`. Configurable acceptance follows Decision 64.

If all ingested records are excluded for invalid keys, eligible counts and matched records are zero and there are zero overall comparison units. Overall match rate is `N/A`. Strict acceptance cannot pass.

### Stage-based outcomes with overlapping conversion errors

Use ID as the reconciliation key and Decimal conversion for Amount. Select Report and continue and Exclude and report for invalid keys. For this fixture only, `NULL` denotes an actual null key.

| Source ID | Source Amount | Target ID | Target Amount | Primary outcome |
| --- | --- | --- | --- | --- |
| 101 | 100 | 101 | 100 | `EXACT_MATCH` |
| 102 | ABC | 102 | 200 | `CONVERSION_ERROR` for the established pair |
| NULL | XYZ | — | — | `INVALID_KEY` on source, with a secondary conversion diagnostic |
| 104 | 400 | 104 | 400 | `EXACT_MATCH` |
| 105 | DEF | — | — | `SOURCE_ONLY`, with a secondary conversion diagnostic |

There are five original source records and three original target records. Two exact pairs and one retained conversion-error pair yield three compared pairs. One source-only record adds a fourth overall comparison unit. The invalid-key exclusion leaves four eligible source records and three eligible target records. There are zero ordinary mismatched pairs, target-only records, and conversion exclusions. The two secondary conversion diagnostics in this fixture affect two distinct source records and add no primary outcomes. Strict acceptance is `FAIL`.

| Metric | Calculation | Result |
| --- | --- | ---: |
| Paired match rate | 2 / 3 × 100 | 66.67% |
| Overall match rate | 2 / 4 × 100 | 50.00% |
| Eligible source coverage | 2 / 4 × 100 | 50.00% |
| Eligible target coverage | 2 / 3 × 100 | 66.67% |
| Original source coverage | 2 / 5 × 100 | 40.00% |
| Original target coverage | 2 / 3 × 100 | 66.67% |

### Unresolved duplicate residuals

For key `201`, use source amounts `100, ABC` and target amounts `200, 300`, with Decimal conversion, Report and continue, and Match identical records first. An independent key `202` has one exact pair at amount `500`. Key `201` has no exact normalized occurrences and a two-by-two ambiguous residual. All four key `201` records are excluded as `DUPLICATE_UNRESOLVED`. The failed `ABC` value is a secondary diagnostic. Key `202` remains the only eligible record on each side. The defined 100% overall rate for the eligible population does not permit Strict acceptance to pass. With Exclude and report instead, key `201` has primary `DUPLICATE_EXCLUDED` and retains the diagnostic.

### Unresolved deduplication followed by successful matching

Use two source records with distinct reconciliation keys `301` and `302` and the same deduplication group. Request order-based deduplication using a separate source ordering value configured as numeric. One ordering conversion fails. Under Report and continue, retain both originals, record the unresolved requested deduplication, and apply reconciliation independently. With exact target counterparts for both reconciliation keys and equal comparison amounts, both pairs are `EXACT_MATCH`. No record is removed, no reconciliation duplicate group is implied, and Strict acceptance is `FAIL` despite 100% agreement.

### Exact-first keyless occurrence attribution

Enable case normalization. Source originals in ingested order are `S1: APPLE`, `S2: apple`, `S3: apple`, `S4: BANANA`, and `S5: Orange`. Target originals are `T1: apple`, `T2: Apple`, `T3: banana`, and `T4: Grapes`. The fixture uses the shown original order to select among equally suitable occurrences.

| Signature | Source / target count | Exact contributors | Rule-based contributors | Surplus contributors |
| --- | --- | --- | --- | --- |
| apple | 3 / 2 | S2 and T1 | S1 and T2 | S3 on source |
| banana | 1 / 1 | — | S4 and T3 | — |
| orange | 1 / 0 | — | — | S5 on source |
| grapes | 0 / 1 | — | — | T4 on target |

Contributor attribution explains which occurrences count toward each outcome without asserting business identity or ordinary paired-record comparisons. There is one exact matched occurrence, two rule-based matched occurrences, two source-only occurrences and one target-only occurrence. All five source and four target records are eligible, with six overall comparison units. Overall rate is `3 / 6 × 100 = 50.00%`. Eligible and original source coverage both equal `3 / 5 × 100 = 60.00%`. Eligible and original target coverage both equal `3 / 4 × 100 = 75.00%`. Paired match rate and ordinary mismatched pairs are `N/A`. Strict acceptance is `FAIL`.

The R04 example `A, A, B, C` versus `A, B, B, C` still yields three matches and one surplus on each side, for 60% overall.

## Acceptance criteria

- **R11-AC-001** — Configuration gate and snapshot. With valid inputs, capture the effective configuration and verify later configuration edits do not mutate its snapshot. In separate cases, invalidate each listed configuration prerequisite, including acceptance settings and resource limits, and verify blocking errors and nonblocking warnings are distinguishable and the former prevent successful completion. Verify an incomplete data-dependent check shows pending and permits preparation once preliminary checks pass. Verify a known preliminary blocker prevents initiation. (R11-FR-001, R11-BR-008)
- **R11-AC-002** — Processing sequence and Strict schema gate. Trace an execution through the logical stages. Verify exact-record deduplication uses original values, key-based deduplication uses normalized keys, and no removal occurs before deduplication keys and ordering values validate. Under Strict schema validation verify a required explicit conversion resolves the incompatibility only on success, without assuming a particular schedule for still-open checks. For a failed required Strict schema conversion under Report and continue, verify `VALIDATION_FAILED` before matching and no successful result. Exercise the same gate for invalid keys or duplicate policy blockers and verify valid preparation may proceed. (R11-FR-003, R11-BR-002, R05-BR-002)
- **R11-AC-003** — Conversion policies. Use an invalid value for a configured conversion. Verify default Strict blocking prevents success and preserves original values with actionable diagnostics. With explicit Report and continue, verify affected records and columns are flagged with reasons, original values remain traceable, and remaining valid data can proceed under approved mode rules. Verify failures are distinct from nulls. For an ordinary comparison error in an established pair, verify the affected cell and pair are conversion errors and remaining applicable cells still have outcomes. Verify key-component and keyless-signature failures exclude only the affected records from matching and keep the original references and failure reasons. (R11-FR-002, R11-BR-003, R11-BR-008)
- **R11-AC-004** — Deduplication and key policies. Verify deduplication defaults off and configurations can differ by side. Enable it, check the audit and original references, and verify key revalidation detects a normalization-induced collision. Exercise configured invalid-key and remaining duplicate-key policies. Verify default null ordering and unresolved ties follow R08 and invalid order data does not silently remove records. With Report and continue, fail a deduplication key conversion and then an ordering conversion. Verify no failed-key record or affected ordering group is removed, no string fallback is attempted, and the later duplicate policy evaluates reconciliation independently. (R11-FR-003, R11-BR-001, R11-BR-002, R11-BR-004)
- **R11-AC-005** — Key matching and identical-first. Run key matching with shuffled rows, single and composite keys, and excess keys on each side. Within a duplicated key group, verify initial matches use exact normalized values with no rounding or tolerance. Verify a single residual pair can use configured comparison rules and ambiguous residual records remain unresolved. (R11-FR-004, R11-NFR-001, R11-BR-004)
- **R11-AC-006** — Positional pairing. Compare two datasets with unequal eligible counts and no reconciliation keys. Verify positional pairing, trailing records, and original references. Enable preprocessing that shifts alignment and verify a warning. Run the R04 four-position conversion fixture with Report and continue. Verify the error pair stays at position 2 and positions 3 and 4 still match exactly. (R11-FR-005, R11-BR-001)
- **R11-AC-007** — Keyless matching and equality. Use duplicate occurrences, a rounded-equivalent selected value, and unequal selected values. Shuffle inputs and verify occurrence totals and access to original records. Verify tolerance is disallowed and different values are not paired. If signatures or hashes are used, force a collision between unequal values and verify no false match occurs. Verify keyless rejects disabled null equality, valid normalized nulls group deterministically, and a failed conversion excludes an occurrence that cannot form a valid signature. Reproduce the case-normalization fixture and verify exact-first attribution, stable original-order tie breaking, same aggregate counts independent of working traversal, and inapplicable paired metrics. (R11-FR-006, R11-NFR-001, R11-BR-004, R11-BR-007)
- **R11-AC-008** — Cell and paired outcomes. Use fixtures yielding all eight applicable cell outcomes. Verify explanations and exclusion of ordinary comparison columns from statistics. Verify a paired conversion error takes precedence over mismatch, a value or null mismatch takes precedence over otherwise matching cells, a rule-based match takes precedence over exact matching cells, and an entirely exact eligible pair is exact. Verify the rounding-versus-tolerance example yields one rounded-match cell. Verify exact plus genuine original-null matches can produce an exact record, explicitly normalized null equality contributes to a rule-based match, and disabled null equality yields a mismatch. Run the three R10 rounding and tolerance examples and verify both the primary outcomes and unrounded difference values. Exercise paired, invalid-key, keyless signature, side-only and excluded-column Excel error cases. Under Strict conversion failure policy, verify a preserved error in an included ordinary comparison column blocks before matching with and without configured conversion. Verify an excluded-only error does not independently block. Verify EXCEL_CELL_ERROR, established primary precedence, originals, strict blocking where applicable and no matches of actual errors. (R11-FR-007, R11-FR-008, R11-BR-005, R10-BR-003)
- **R11-AC-009** — Primary accounting. Use fixtures covering matched, unmatched, deduplicated, invalid-key, duplicate-excluded, duplicate-unresolved, and conversion-error records. Verify each original identifier has its original reference and one primary outcome per side. Add a secondary issue and confirm neither the primary count nor original total is inflated. Verify a retained conversion-error pair contributes one record per side under the conversion-error primary outcome and no ordinary mismatch or exclusion. Verify a matching-value exclusion still has one original-side outcome with no paired record. Reproduce the staged overlapping-error, unresolved residual, and unresolved deduplication fixtures. Verify each original has one primary outcome, correct eligibility, and unchanged original lineage. Verify diagnostics use occurrence counts and distinct affected-record counts separately. (R11-FR-008, R11-BR-001, R11-BR-006)
- **R11-AC-010** — Metric arithmetic and mode applicability. Reproduce the worked example and verify all stated counts, denominators, and percentages. Verify intentional deduplication, exclusions, conversion errors, and unresolved duplicate counts separately. For three matched, one source-only and one target-only keyless occurrence, verify a 60% overall match rate, a 40% Overall Unmatched Rate and no ordinary paired mismatch count. In paired modes verify that the Overall Unmatched Rate includes retained error pairs in the denominator and omits quality exclusions and intentional deduplication. Check unavailable metrics are distinguishable from zero. Reproduce the retained-error fixture and verify two matches out of three compared pairs, both rates at 66.67%, and no ordinary mismatches or exclusions. Verify the three zero-record scenarios in all comparison modes, including a populated side with every record excluded. Check side-only classifications, actual rates and metric states, warning status on success, and precedence of blocking validation. Test an applicable zero-denominator column rate and a defined zero-valued rate separately. Recalculate all rates for the overlapping-error and exact-first keyless examples, including eligible and original coverage. Verify excluded unresolved residuals are absent from the eligible counts. Calculate the retained paired Excel error denominator independently. Verify one eligible unit, no increase to match counts, and preserved exclusion and secondary-diagnostic accounting. (R11-FR-009, R11-BR-006, R11-BR-007)
- **R11-AC-011** — Statuses and independent verdict. Verify a successful run with discrepancies can fail acceptance without an engine failure. Exercise blocking validation and execution errors and confirm incomplete results never appear successful. Check the Decision 63 warning cases, including ordinary discrepancies by themselves, actionable continued quality issues, and a valid header-only input. When safe cancellation is supported, verify cancellation without a successful result. (R11-FR-010, R11-BR-008)
- **R11-AC-012** — Result contract and independent consumers. Run the engine without the UI. Verify the authoritative result provides all listed fields or access to them, including acceptance evaluation. In dashboard, investigation, and export, compare counts and record references against the same execution. Apply filters and change pages and verify underlying outcomes and metrics remain unchanged. Verify the stored result retains the required record and dataset associations in paired, unmatched, cell, duplicate-group and occurrence-group detailed exports. Compare the Strict verdict and conversion count buckets across result consumers. With resources available, fail a later execution and verify the retained result keeps its successful status, verdict, and evidence. Complete another successful execution and verify only the new result remains accessible. Check that retained result lookups use its own versions after the active inputs change. (R11-FR-011, R11-NFR-002, R11-BR-009)

## Dependencies

[R02](R02-data-ingestion-and-parsing.md) for ingested data and lineage, [R04](R04-comparison-modes.md), [R05](R05-schema-comparison.md), [R06](R06-column-mapping.md), [R07](R07-key-selection-and-validation.md), [R08](R08-duplicate-handling.md), [R09](R09-data-normalization.md), and [R10](R10-comparison-rules-and-tolerances.md) for modes, schema, mapping, key, duplicate, normalization, and comparison rules, [R12](R12-results-dashboard.md) for acceptance evaluation, [R13](R13-detailed-mismatch-analysis.md) and [R14](R14-report-generation-and-export.md) for result consumption, and R16 and R17 for resource and security constraints.

## Future enhancements

See the [deferred capabilities](future-enhancements.md).

## Open technical decisions

- Validate physical preparation reuse, retained-result capacity and bulk query limits on representative workloads. Headless keyless signatures group by full typed tuple equality and use original-order tie breaking. Use Decision 53 for initial identical-first null equality. Physical encoding remains a design choice. Decisions 54–61 specify conversion and comparison semantics, including rounding, precision and derived carry. Physical numeric storage and bulk cell outcome evaluation remain engineering choices.
- Define conversion-error treatment in per-column evaluated-pair denominators. Reconciliation paired and overall denominators are defined above.
- Validate safe cancellation feasibility and choose physical diagnostic and warning encodings. Decision 63 defines warning-to-status semantics.
