# R07 — Key Selection and Validation

## Approval status

Approved. Implementation is In Progress. Key selection and original diagnostics are implemented. See [criterion evidence](traceability-matrix.md#r07-original-key-evidence).

## Objective

Enable reliable record identification for key-based reconciliation.

## Scope

Configure, recommend, validate, and match reconciliation keys. R08 defines deduplication keys and remaining duplicate reconciliation key policies.

## Functional requirements

- **R07-FR-001** — Key selection and lineage. Allow configurable single-column and composite reconciliation keys from valid mapped column pairs, including pairs excluded from ordinary value comparison. Preserve the correspondence of source and target key components, original key values, and record references for investigation and reporting.
- **R07-FR-002** — Key recommendations. Use both datasets to provide statistical key recommendations. Consider uniqueness, nulls, duplicates, source-to-target compatibility, and suitability of selected column combinations.
- **R07-FR-003** — Key validation and statistics. Validate column existence, source-to-target mapping, type compatibility, and composite validity, including for keys excluded from ordinary value comparison. Preserve and report inferred type differences. Treat unavailable type evidence distinctly from type incompatibility and apply normal key validation to header-only inputs. An explicit compatible type configuration can resolve a type incompatibility under Strict schema validation when the required conversion succeeds. Apply R09’s configured policy to conversion failures and do not count a failure as resolution. Report null, duplicate, distinct, and common key counts and validation results. Check required key configuration and known mapping and type blockers before preparation. Show checks requiring actual converted values as pending. Evaluate those checks during preparation after the applicable normalization and deduplication stages under R11.
- **R07-FR-004** — Post-processing validation. Revalidate reconciliation key uniqueness after applicable normalization and optional deduplication. Surface collisions introduced by normalization.
- **R07-FR-005** — Invalid key reporting. Under Exclude and report, report affected records, key components, and reasons for exclusion.

## Configuration and defaults

Invalid key policy supports Strict and Exclude and report. The default is Exclude and report.

## Original and prepared key diagnostics

[Decision 49](open-decisions.md#decision-49--original-and-prepared-key-diagnostics) defines original tuple counts, population, duplicate units, cross-side distinct keys and advisory search coverage. Prepared-key evidence remains downstream.

## Business rules

- **R07-BR-001** — Key requirements by mode. Require valid reconciliation keys in key-based mode. Row-position and keyless comparison do not require keys.
- **R07-BR-002** — Recommendation approval. Recommendations are informational. Select or change keys only with user approval.
- **R07-BR-003** — Composite nulls. A null component invalidates the entire composite key. Null reconciliation keys never match. Under Report and continue, a failed reconciliation key component conversion excludes its record from matching as `CONVERSION_ERROR`. Preserve the original record and diagnostics and account for the record on its original side. A failed component is distinct from a null key and a partially converted key cannot be used to match. Under Report and continue with an invalid key and a separate ordinary comparison conversion failure, use `INVALID_KEY` as primary when the record is excluded by the invalid-key policy. Keep the ordinary failure as a secondary diagnostic. A key component that fails conversion follows the distinct key-conversion exclusion policy. A preserved Excel error in a reconciliation key follows the existing invalid-key policy and carries `EXCEL_CELL_ERROR`. An error is distinct from null.
- **R07-BR-004** — Exact normalized equality. Match valid reconciliation keys by exact equality after applicable normalization. Numeric and temporal tolerances are prohibited for key matching. R08 governs remaining duplicate reconciliation keys.
- **R07-BR-005** — Strict invalid keys. Block reconciliation when invalid keys remain under Strict.
- **R07-BR-006** — Exclude and report invalid keys. Exclude records with invalid reconciliation keys from matching while preserving the original records and including them in record accountability.

## Validation and error handling

Validate known incompatible active key components before preparation, even when excluded from ordinary comparison. Explicit compatible conversions and unknown prepared domains are pending until data-dependent validation. Preserve Flexible schema behavior for ordinary mappings. Apply R09 conversion handling and R08’s separate policy for remaining duplicate reconciliation keys.

## Examples and edge cases

- For selected key `(Account ID, Region)`, a record with a null region has an invalid key even if the account ID is present.
- Trimming can make `A` and ` A ` share a normalized key. Report the collision and apply the governing duplicate policy.

## Acceptance criteria

- **R07-AC-001** — Single, composite, and excluded keys. Choose a valid single pair, then use two mapped pairs with individually nonunique components and unique tuples. Verify key binding, component selection, and exact tuple matching. Exclude a selected pair from ordinary comparison and verify matching is unchanged and original key values and record references remain available. Attempt selection from a missing or invalid mapping and verify rejection. (R07-FR-001, R07-FR-003, R07-BR-004)
- **R07-AC-002** — Recommendations. Use source and target fixtures with unique, null-containing, duplicated, incompatible, and suitable composite candidates. Verify recommendations take these characteristics into account and the active key selection remains unchanged until the user approves a change. (R07-FR-002, R07-BR-002)
- **R07-AC-003** — Key statistics. Verify null, duplicate, distinct, and common key statistics on both sides against approved counting definitions and verify composite validity diagnostics. For a pair with different inferred types under Strict schema validation, verify that explicit successful conversion to compatible types resolves the type incompatibility while the inferred difference stays visible. Use a failing value and verify application of the configured policy without treating the incompatibility as resolved. Verify a configured key passes applicable preliminary checks while data-dependent type or uniqueness checks stay pending until preparation. (R07-FR-003, R07-BR-003)
- **R07-AC-004** — Composite nulls and policies. Use null components on both sides of a composite key, including a component excluded from ordinary comparison. Verify no null key pair matches. Under Strict invalid-key policy, verify invalid keys block execution. Under the default Exclude and report invalid-key policy, verify the records are omitted from matching and accounted for with original references, components, and reasons. Under Report and continue, use a failed conversion on one component of a composite key whose other components match the target. Verify the record cannot match, is accounted for as `CONVERSION_ERROR` with original key and diagnostic details, and is not treated as an ordinary null or invalid-key exclusion. Use a genuine null key and a separate ordinary conversion failure under Exclude and report. Verify an excluded `INVALID_KEY` outcome, a secondary error, and one original-side accounting row. Repeat with a preserved Excel error component. Verify existing invalid-key policy, original lineage and the distinct reason. (R07-FR-003, R07-FR-005, R07-BR-003, R07-BR-005, R07-BR-006, R11-BR-006)
- **R07-AC-005** — Collisions and duplicate handling. Normalize distinct original keys to the same value. Verify the resulting collision appears in revalidation. Repeat with optional deduplication and verify the remaining keys are checked and R08 governs any residual duplicated keys. (R07-FR-004, R07-BR-004)
- **R07-AC-006** — Mode and tolerance restrictions. Verify key-based mode needs valid keys even with valid mapped comparison columns. Verify row-position and keyless modes accept configurations without keys. For unequal normalized numeric and temporal keys, verify an ordinary comparison tolerance cannot make the key pair match. (R07-FR-001, R07-BR-001, R07-BR-004)

## Dependencies

[R04](R04-comparison-modes.md) for modes, [R06](R06-column-mapping.md) for mapped column pairs, [R08](R08-duplicate-handling.md) for deduplication and residual duplicate key policies, [R09](R09-data-normalization.md) for normalization, [R10](R10-comparison-rules-and-tolerances.md) for equality rules, and R11 for execution and accountability.

## Future enhancements

See the [deferred capabilities](future-enhancements.md).

## Open technical decisions

The recommendation algorithm and practical composite-key search limits are open. Decision 49 resolves original populations, units and stages. Qualify budgets and coordinate prepared diagnostics with R08/R09/R11. Coordinate interaction between invalid-key and remaining-duplicate policies under R08.
