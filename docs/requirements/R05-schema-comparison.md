# R05 — Schema Comparison

## Approval status

Approved. Implementation is In Progress. Structural reporting and preliminary policy have executed evidence. Integrated acceptance is Not Tested. See [criterion evidence](traceability-matrix.md#r05-schema-comparison-evidence).

## Objective

Identify structural similarities and differences before record reconciliation.

## Scope

Report dataset structure and apply the selected schema policy to the mapping and execution prerequisites.

## Functional requirements

- **R05-FR-001** — Structural comparison. Report both column counts and original column names, common columns, source-only and target-only columns, original inferred data type differences, column order differences, and duplicate or ambiguous column names. Report intentional exclusions separately from unresolved schema differences.
- **R05-FR-002** — Column name matching. Support case-sensitive and case-insensitive name matching while preserving original names. Detect ambiguity introduced by case-insensitive matching and surface it without choosing a candidate.
- **R05-FR-003** — Schema policies. Support Strict and Flexible schema comparison.
- **R05-FR-004** — Revalidation. Revalidate schema and mappings when the active parsing or schema configuration changes. Require valid mappings and at least one valid mapped ordinary value comparison column for execution. Revalidate affected evidence when changed parsing settings are applied or the active input is replaced. Unapplied drafts do not modify the current schema evidence and prevent execution under R02.

## Configuration and defaults

Column name matching defaults to case-insensitive. Schema policy defaults to Flexible.

## Business rules

- **R05-BR-001** — Informational differences. Treat inferred types as informational unless the user explicitly configures them for subsequent processing. Unavailable type inference is distinct from a type incompatibility. Header-only schemas remain available for ordinary schema and mapping validation. Column order differences are informational in both policies and do not independently prevent reconciliation.
- **R05-BR-002** — Strict exclusions and type compatibility. Treat explicitly excluded mapped columns and explicitly excluded unmatched source-only or target-only columns as resolved structural differences for execution validation. Do not automatically exclude unmatched columns. Block execution while any reconciliation-relevant, non-excluded structural incompatibility remains. Valid explicit mappings can resolve applicable naming differences. An inferred type difference alone does not block execution. Keep it visible and allow explicit configuration of compatible comparison data types. If conversion is required to resolve an incompatibility, it must succeed before Strict validation is satisfied. Apply the configured R09 conversion failure policy to failures without marking the incompatibility resolved. Do not convert values implicitly. Record known non-excluded structural blockers during preliminary validation. Show an applicable unresolved conversion-dependent check as pending until reconciliation preparation. If the required conversion fails, mark the execution `VALIDATION_FAILED` before matching even when Report and continue is configured.
- **R05-BR-003** — Flexible policy. Allow reconciliation using valid selected mapped columns. Report unmapped columns and structural differences. Allow compatible mappings between differently named columns and mappings with different inferred types, subject to warnings and subsequent validation.

## Validation and error handling

Detect duplicate and ambiguous names surfaced by R02. Require valid mappings and block reconciliation when no valid comparison columns remain.

## Examples and edge cases

- `Customer_ID` and `customer_id` may match by name in case-insensitive mode. If a dataset contains both names, report the ambiguity without choosing one.
- An order-only difference in otherwise identical schemas is informational even under Strict.
- Source `created_timestamp` and target `updated_timestamp` are unmatched. Strict may pass after the user explicitly excludes each and the remaining schema and comparison mappings validate.
- Source `customer_id` is inferred as Integer and target `customer_id` as String. Explicit Integer configuration on both sides may satisfy Strict when conversion succeeds and the remaining requirements are met.

## Acceptance criteria

- **R05-AC-001** — Schema report. Compare identical schemas, then fixtures with an added column on each side and a valid common column. Verify both counts, name lists, common columns, and the correct side for each unmatched column. (R05-FR-001)
- **R05-AC-002** — Case policy and ambiguity. Compare `Customer_ID` and `customer_id` under the default setting and verify they can match with original names preserved. Switch to case-sensitive matching and verify there is no automatic name match for those names. Introduce duplicate and case-colliding names and verify they are reported with no silently selected match. (R05-FR-001, R05-FR-002, R05-FR-004)
- **R05-AC-003** — Order and Strict type compatibility. Verify an order-only difference is visible and independently blocks neither Strict nor Flexible. In Strict, map `customer_id` inferred as Integer on source and String on target. Verify the inferred difference is reported and no implicit conversion occurs. Explicitly configure Integer for both inputs. Once conversion succeeds and other requirements hold, verify Strict passes while the inferred differences remain visible. With an unconvertible value, verify the configured policy applies and the failure is not counted as resolving the incompatibility. Verify preliminary validation can pass with a conversion-dependent check explicitly pending, allowing preparation. In a failed conversion trial with Report and continue, verify `VALIDATION_FAILED`, no matching, and no published successful result. (R05-FR-001, R05-BR-001, R05-BR-002, R11-BR-002)
- **R05-AC-004** — Strict exclusions, mapping, and blocking. In Strict, leave unmatched columns on each side and verify they are reported and block execution before explicit exclusion. Explicitly exclude both and a mapped pair in separate trials. Verify exclusions are reported separately, other non-excluded incompatibilities still block, and execution can proceed only when the remaining requirements hold with at least one valid mapped ordinary comparison column. Verify a valid explicit mapping can resolve an applicable naming difference. (R05-FR-001, R05-FR-003, R05-FR-004, R05-BR-002)
- **R05-AC-005** — Flexible mapping and warnings. With Flexible selected by default, use valid mapped comparison columns alongside unmapped columns and a compatible explicit mapping of differently named columns. Verify execution is allowed subject to validation and differences remain visible. For differing inferred types, verify a warning and subsequent validation. Include a header-only schema and verify unavailable evidence does not create a type incompatibility. (R05-FR-003, R05-BR-003)
- **R05-AC-006** — Invalidation and empty comparison scope. Apply changed parsing settings or change the schema policy and verify both schema and mappings are revalidated. Verify an unapplied parsing draft blocks execution without replacing existing schema evidence. Remove all valid comparison mappings and verify execution is blocked in both policies. (R05-FR-004, R05-BR-002, R05-BR-003)

## Dependencies

[R02](R02-data-ingestion-and-parsing.md) for original names, [R03](R03-data-preview-and-profiling.md) for inferred types, [R06](R06-column-mapping.md) for mappings and exclusions, [R09](R09-data-normalization.md) for explicit types, and R11 for execution.

## Future enhancements

See the [deferred capabilities](future-enhancements.md).

## Open technical decisions

R11 defines the preliminary and data-dependent gate. The physical placement and implementation of conversion-dependent checks within preparation remain technical design decisions.
