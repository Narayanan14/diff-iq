# R08 — Duplicate Handling

## Approval status

Approved. Implementation is Not Started. Verification is Not Tested.

## Objective

Provide transparent handling of exact duplicate records and duplicate reconciliation keys while accounting for all original records.

## Scope

Duplicate detection and reporting, optional deduplication of working datasets, and policies for remaining duplicate reconciliation keys.

## Functional requirements

- **R08-FR-001** — Duplicate detection. Detect exact duplicate records and duplicate reconciliation keys independently. For duplicate key groups, report the number of distinct duplicated keys, all records in those groups, and excess records beyond the first occurrence of each key.
- **R08-FR-002** — Deduplication configuration. Allow source and target to configure deduplication independently. Support exact-record and key-based deduplication with single or composite deduplication keys. Deduplication keys may differ from reconciliation keys.
- **R08-FR-003** — Independent deduplication preview. Provide a deduplication preview before execution. Run preview as a separate preparation operation using applicable normalization and conversion without executing reconciliation. Evaluate the strategy and show proposed retained and removed records while preserving originals. Invalidate the preview on relevant data or settings changes. During execution revalidate preparation or reuse it only when validity can be established.
- **R08-FR-004** — Deduplication strategies. Support Keep First, Keep Last, and order-based deduplication. Keep First and Keep Last use ingested record order within the relevant duplicate group. Order-based selection supports one or more ordering columns, separate ascending or descending direction per column, and explicit null ordering.
- **R08-FR-005** — Ordering ties. Support Keep First, Keep Last, leaving the duplicate group unresolved, and Strict blocking for ordering ties. Apply first and last using ingested order among tied records.
- **R08-FR-006** — Deduplication audit. Record retained and removed records. Include the dataset side, original record identifiers, duplicate group or key, retained record reference, removed record references, strategy, ordering columns and relevant values, and reasons for retention or removal. Distinguish intentional deduplication from data quality exclusions.
- **R08-FR-007** — Residual duplicate policies. Support Strict, Exclude and report, and Match identical records first for remaining duplicate reconciliation keys after optional deduplication and key revalidation. Apply these policies when the selected reconciliation key is excluded from ordinary value comparison.
- **R08-FR-008** — Duplicate exclusions. Under Exclude and report, identify any key duplicated on either side. Exclude and report all records and duplicate groups for these keys across both datasets, including an opposite-side singleton. Preserve original record accountability.

## Configuration and defaults

Deduplication is disabled by default. Order-based deduplication defaults to `NULLS LAST` independently of direction and supports `NULLS FIRST`. The ordering-tie default is to leave the duplicate group unresolved. The default remaining duplicate reconciliation key policy is Exclude and report.

## Business rules

- **R08-BR-001** — Working records and original lineage. Deduplicate working datasets only. Preserve all ingested records and original row references for retained and removed records.
- **R08-BR-002** — Duplicate basis. Use original record values for exact-record deduplication and applicable normalized deduplication key values for key-based deduplication.
- **R08-BR-003** — Validation before removal. Validate deduplication keys and ordering values before removal. Apply the relevant conversion and validation policies to invalid ordering values. String ordering is prohibited as a fallback for typed values that fail conversion. Under Report and continue, keep records whose deduplication key conversion fails without substituting null or using the failed key to deduplicate. If an ordering conversion fails, leave the affected deduplication group unresolved, retain its records and diagnostics, and perform subsequent applicable reconciliation validation and duplicate handling.
- **R08-BR-004** — Unresolved ties. Preserve unresolved duplicate groups without arbitrarily reducing them to one record. An unresolved deduplication group does not by itself classify the records as an unresolved reconciliation duplicate group. The reconciliation key policy applies separately. Preserve unresolved requested deduplication as a quality issue while processing eligible records under reconciliation rules. It blocks Strict acceptance even when reconciliation matches every eligible record.
- **R08-BR-005** — Strict residual duplicates. Under Strict, block reconciliation when duplicate reconciliation keys remain.
- **R08-BR-006** — Exact identical-first and residual matching. Within each affected reconciliation key group, initially match eligible occurrences by exact equality of applicable normalized comparison values. Preserve occurrence counts. Absolute numeric, relative numeric, and temporal tolerances and comparison rounding are prohibited at this stage. Remove only the matched occurrences from the candidate lists. If exactly one unmatched record remains on each side, pair them for value comparison and then apply compatible configured rounding and tolerances. Classify one-sided leftovers as source-only or target-only. Where multiple residual records remain and reliable pairing is ambiguous, classify the affected residual group as unresolved. Do not pair by position, implementation order, or approximate equality. An ordinary comparison conversion failure cannot supply valid initial identical values. When ambiguity remains, excluded residuals have primary `DUPLICATE_UNRESOLVED` with original contributor references and secondary conversion diagnostics where applicable. Exclude and report retains `DUPLICATE_EXCLUDED` as primary for its excluded records and records other issues separately. A preserved Excel error never supplies valid identical-first evidence, including for the same error code on both sides. Preserve the applicable existing residual and primary outcome rules.
- **R08-BR-007** — Mode applicability. Apply remaining duplicate reconciliation key policies only in key-based mode. Row-position mode retains duplicates unless deduplication is explicitly enabled and warns when positional alignment changes. Keyless mode uses multiset occurrence matching. Optional deduplication is independent of mode.

## Validation and error handling

After optional deduplication, revalidate reconciliation keys under R07. A Strict ordering tie and Strict residual duplicate policy are separate blocking conditions. R09 governs explicit typed conversion, and R04 governs eligibility and positioning.

## Examples and edge cases

- Key `101` occurs three times and key `102` occurs twice. There are two distinct duplicated keys, five affected records, and three excess records.
- For order-based selection, common choices include latest update timestamp, earliest creation timestamp, highest version number, and lowest sequence number.
- If `101` is duplicated on the source and occurs once on the target, Exclude and report accounts for all occurrences on both sides even when the selected key pair is excluded from ordinary value comparison.
- Within one key group, source amounts `100` and `200` and target amounts `100.01` and `200` have an initial exact pair at `200`. Pair the remaining `100` and `100.01`, then classify them as a rule-based match at absolute tolerance `0.05`.

## Acceptance criteria

- **R08-AC-001** — Duplicate detection and counts. Use fields that produce both exact duplicates and different records sharing the same key. Verify separate reporting. For key group sizes three and two, verify two duplicated keys, five affected records, and three excess records. (R08-FR-001)
- **R08-AC-002** — Independent opt-in and preview. With default settings, verify deduplication removes nothing. Enable exact-record deduplication on source and configure a distinct single deduplication key and a distinct composite deduplication key on target in separate trials. Verify previews show affected groups and prospective retained and removed records before execution. Confirm original data stays unchanged. Change a relevant dataset or setting after preview and verify invalidation. Verify preview normalization and conversion are used without starting reconciliation. On execution verify revalidation or verified reuse of compatible preparation. (R08-FR-002, R08-FR-003, R08-BR-001)
- **R08-AC-003** — Deduplication basis and ingested order. Use exact duplicates in original data and records made equal only by normalization. Verify exact-record deduplication groups by original values and key-based deduplication groups by normalized selected keys. Run Keep First and Keep Last on the same group and verify the appropriate ingested positions survive in working data. (R08-FR-002, R08-FR-004, R08-BR-002)
- **R08-AC-004** — Order, direction, and nulls. Use timestamps and version numbers as ordered fields in separate and combined configurations. Verify each field’s direction and precedence. Test ascending and descending with default `NULLS LAST`, then with `NULLS FIRST`, and verify the retained record in each configuration. (R08-FR-004)
- **R08-AC-005** — Tie policies. Use a group tied on all configured order columns. Verify the default leaves it unresolved, Keep First and Keep Last follow ingested order, and Strict blocks. Verify an unresolved group is not reduced arbitrarily. Under Report and continue, verify a failed ordering conversion leaves the entire affected deduplication group intact with diagnostics and verify a later reconciliation duplicate policy is applied on its own terms. Verify the R11 distinct-key unresolved-deduplication fixture preserves actual matched dispositions and causes Strict acceptance to fail. (R08-FR-005, R08-BR-004)
- **R08-AC-006** — Invalid deduplication inputs. Use an invalid typed timestamp or numeric order value and an invalid deduplication key in separate trials. Verify validation happens before removal and the applicable conversion policy is used without string-sort fallback. Under Report and continue, verify a failed deduplication key is not used or replaced with null and no affected record is removed. Verify a failed ordering conversion retains the affected group with diagnostics and a valid subsequent reconciliation path remains available. (R08-BR-003, R11-FR-003)
- **R08-AC-007** — Audit completeness and preservation. After deduplicating both sides, verify the audit records the side, original IDs and references, group, retained and removed references, strategy, applicable columns and ordering values, and reasons. Verify originals remain available and removal is distinguishable from data quality exclusions. (R08-FR-006, R08-BR-001)
- **R08-AC-008** — Strict and cross-dataset exclusion. After optional deduplication leaves a duplicated key on one side, exclude that selected key from ordinary value comparison. Verify Strict residual duplicate policy still blocks. Under the default policy, verify that all remaining occurrences on both sides are excluded and reported, including the opposite-side singleton. Verify the records remain accounted for. (R08-FR-007, R08-FR-008, R08-BR-005)
- **R08-AC-009** — Exact identical-first and residuals. Within one key group, verify exact normalized equality matches only the shared occurrences, including repeats. In the `100`, `200` versus `100.01`, `200` fixture, verify `200` matches first and `0.05` absolute tolerance can accept `100` versus `100.01` only after the residual pair is established. Repeat with unequal normalized values that would round to the same number, meet relative tolerance, or meet temporal tolerance. Verify none are treated as initially identical. Verify a single residual pair can use compatible configured rules, one-sided leftovers receive side-only classifications, and ambiguous multi-record residuals remain unresolved regardless of configured approximate rules or input order. Verify the R11 ambiguous residual fixture excludes all four residual originals as `DUPLICATE_UNRESOLVED` and keeps the failed value as a secondary diagnostic. Repeat under Exclude and report and verify `DUPLICATE_EXCLUDED` stays primary. Include equal Excel error codes in the compared fields of a key group. Verify they supply no identical-first match and retain distinct diagnostics. (R08-FR-007, R08-BR-006, R10-BR-004)
- **R08-AC-010** — Mode behaviour. Verify that key-based mode applies remaining duplicate reconciliation key policies, row-position mode retains duplicates when deduplication is off and warns when deduplication shifts alignment, and keyless mode preserves occurrence counts. Enable optional deduplication in each mode and verify it is available independently of residual key policy. (R08-FR-002, R08-BR-007)

## Dependencies

[R02](R02-data-ingestion-and-parsing.md) for original values and lineage, [R03](R03-data-preview-and-profiling.md) for profiling, [R04](R04-comparison-modes.md) for modes, [R06](R06-column-mapping.md) for column roles, [R07](R07-key-selection-and-validation.md) for key revalidation, [R09](R09-data-normalization.md) for normalization and conversion, [R10](R10-comparison-rules-and-tolerances.md) for equality, and R11 for execution and accountability.

## Future enhancements

Intelligent duplicate matching, fuzzy duplicate resolution, custom deduplication expressions, and AI-assisted duplicate resolution.

Decision 38 applies existing applicable policies to active deduplication roles. Preserve records and failed-order groups where existing conversion rules require it. Where an Excel error in exact-record deduplication, deduplication ordering or another active operation has no defined treatment under those rules, obtain owner resolution before implementing that case.

## Open technical decisions

- Define precise null treatment and deterministic occurrence-level traceability when pairing indistinguishable eligible occurrences under Match identical records first. Exact normalized comparison values define initial identity under R08-BR-006.
- Clarify whether and how excluding an ordinary value comparison column affects its availability as a deduplication key or ordering column.
- Coordinate duplicate detection with R03’s open exact duplicate profiling count definition. Keep R08’s approved duplicate-key group metrics distinct.
- Define physical preview preparation caching or reuse and diagnostic representation. R11 governs the approved stage-based primary outcomes.
