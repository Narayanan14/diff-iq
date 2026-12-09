# R06 — Column Mapping

## Approval status

Approved. Implementation is In Progress. Mapping and preliminary validation are implemented. See [criterion evidence](traceability-matrix.md#r06-column-mapping-evidence).

## Objective

Let users relate source and target columns independently of their original names and positions.

## Scope

Automatic suggestions, one-to-one manual mapping, comparison exclusion, inferred type information, and validation.

## Functional requirements

- **R06-FR-001** — Automatic suggestions. Suggest and display name-based mappings for review using the R05 case-sensitivity policy. Leave ambiguous names unresolved.
- **R06-FR-002** — Manual mapping. Allow creation, modification, and removal of mappings, including pairs with different names. Allow user overrides of suggested mappings.
- **R06-FR-003** — Explicit exclusions and column roles. Allow the user to explicitly exclude mapped columns from ordinary value comparison and to explicitly exclude unmatched source-only and target-only columns. Require user configuration for each exclusion and never automatically exclude unmatched columns to satisfy Strict. Clearly distinguish reconciliation keys, ordinary comparison columns, and excluded columns in configuration and validation. Also distinguish excluded unmatched columns from unmatched columns with unresolved differences.
- **R06-FR-004** — Type information and warnings. Show and retain the original inferred source and target types for mapped columns. Allow mappings with different inferred types, warn about potential incompatibilities, and support explicit configuration of compatible comparison data types.
- **R06-FR-005** — Mapping validation and revalidation. Validate that mapped columns exist and are unambiguous in the active datasets. Apply R05 schema policy and revalidate after a dataset, parsing configuration, or schema matching policy changes.

## Configuration and defaults

Automatic suggestions follow R05’s configured name case-sensitivity. Ordinary comparison uses selected mapped comparison columns.

## Business rules

- **R06-BR-001** — One-to-one mapping. Each source column maps to at most one target column and each target column maps to at most one source column.
- **R06-BR-002** — Excluded column visibility. Keep excluded columns and their original values in the dataset, visible in schema comparison and profiling and available in original record details where applicable. Revalidate affected dataset bindings when parsing changes are applied. Display labels do not replace original column identity.
- **R06-BR-003** — Explicit conversion. Use only explicitly configured normalization or conversion under R09. Mapping alone never converts values. Under Strict, apply R05’s validation rules and the configured conversion failure policy. Successful conversion is required when conversion is needed to resolve an incompatibility. Surface known mapping blockers before initiation and keep type checks requiring actual conversion pending until preparation under R11.
- **R06-BR-004** — User mapping preservation. Revalidate invalidated user mappings without silently replacing them.
- **R06-BR-005** — Independent key and comparison roles. An otherwise valid mapped pair can be a reconciliation key while excluded from ordinary value comparison. Exclusion leaves its selected key role intact. An excluded pair contributes neither ordinary cell-level mismatches nor column comparison statistics. Require at least one valid mapped ordinary comparison column for execution.

## Validation and error handling

Check existence, ambiguity, cardinality, and eligibility of the selected mappings under the active Strict or Flexible schema policy. See R06-FR-005, R06-BR-001, and R06-BR-005.

## Examples and edge cases

- Map source `Customer_ID` to target `customer_number` with a manual mapping.
- An excluded `Notes` column stays visible in profiling and can be inspected in original record details where applicable.

## Acceptance criteria

- **R06-AC-001** — Automatic suggestions. Load matching names and verify visible suggestions under case-sensitive and case-insensitive settings. Introduce ambiguous candidates and verify a mapping is not silently selected. (R06-FR-001)
- **R06-AC-002** — Manual mapping lifecycle. Create a mapping for differently named columns, override a suggestion, modify the mapping, and remove it. Verify each operation is reflected in the active mappings. (R06-FR-002)
- **R06-AC-003** — Nonunique and invalid pairs. Try to map one source to multiple targets and multiple sources to one target. Verify neither configuration validates. Repeat with a nonexistent or ambiguous column and verify the issue is reported. (R06-FR-005, R06-BR-001)
- **R06-AC-004** — Exclusion visibility and key roles. Explicitly exclude a mapped comparison pair and unmatched columns on both sides. Verify configuration and validation distinguish keys, ordinary comparisons, and excluded columns, and schema reports intentional exclusions separately from unresolved differences. Verify all excluded values are unchanged and remain visible in schema, profiling, and applicable original record details. Keep an excluded pair selected as a key, verify it still matches records, and verify it contributes no ordinary cell-level mismatches or column comparison statistics. Remove the last ordinary comparison pair and verify execution is blocked. Include a typed Excel error in an excluded-only column and verify quality evidence remains visible. Exercise an excluded comparison column that is still a reconciliation key and verify the key policy applies to its error. (R06-FR-003, R06-BR-002, R06-BR-005)
- **R06-AC-005** — Type warnings and conversion. Map columns with different inferred types. Verify those original types and a compatibility warning remain visible, mapping alone preserves values, and conversion occurs only after explicit type configuration. Under Strict, verify that successful conversion can resolve an applicable incompatibility and unsuccessful conversion follows the configured policy without resolving it. Verify an unresolved conversion-dependent mapping check is pending before preparation, and that a blocking failed required conversion under Strict yields `VALIDATION_FAILED` even with Report and continue. (R06-FR-004, R06-BR-003)
- **R06-AC-006** — Revalidation and comparison readiness. Replace an input, change its parsing, and change the schema matching policy in separate trials. Verify the active mappings are revalidated against the selected policy, stale or ambiguous mappings are flagged without silent replacement, and execution is blocked when no valid comparison columns remain. (R06-FR-005, R06-BR-004, R06-BR-005)

## Dependencies

[R02](R02-data-ingestion-and-parsing.md) for active columns and original values, [R03](R03-data-preview-and-profiling.md) for profiling, [R05](R05-schema-comparison.md) for schema policy, [R07](R07-key-selection-and-validation.md) and [R08](R08-duplicate-handling.md) for distinct column roles, [R09](R09-data-normalization.md) for conversions, and R13 for original record details.

## Future enhancements

One-to-many and many-to-one mappings, derived columns, custom transformation expressions, and AI-assisted semantic mapping.

## Open technical decisions

Clarify remaining interactions between ordinary comparison exclusions and the choice of deduplication keys or ordering columns under R08. The reconciliation key role is independent of ordinary comparison exclusion.
