# R10 — Comparison Rules and Tolerances

## Approval status

Approved. Implementation is In Progress. The configuration and prescribed-cell foundation has [scoped acceptance evidence](traceability-matrix.md#r10-comparison-rule-evidence). R11 pairing, attribution and authoritative execution remain pending.

## Objective

Determine whether paired values are equivalent under explicitly configured comparison rules.

## Scope

Typed value equality, numeric and temporal tolerances, decimal rounding, null equality, cell-level outcomes, and explainability. Keyless comparison uses only compatible deterministic equality.

## Functional requirements

- **R10-FR-001** — Comparison configuration. Support global comparison defaults and column-specific overrides. Apply compatible rules by configured type and mode.
- **R10-FR-002** — Absolute tolerance. Match two numeric values when `abs(target - source) <= absolute tolerance`. Use unrounded normalized operands, including when configured rounding fails to establish equality.
- **R10-FR-003** — Relative tolerance. Calculate `abs(target - source) / abs(source) * 100` and match when the percentage is at or below the configured relative tolerance percentage. Use the unrounded normalized source as the reference denominator and both unrounded normalized operands for the difference.
- **R10-FR-004** — Combined tolerances. When both numeric tolerances are configured, support ANY to accept either condition and ALL to require both. Use unrounded normalized operands for both conditions under ANY and ALL.
- **R10-FR-005** — Decimal rounding. Support configurable decimal rounding for the rounded-equality check using decimal-safe arithmetic. Preserve original values and distinguish rounding-based matches from exact and normalization-based matches. Apply rounding only when configured. Test rounded equality on rounded normalized values. Keep the normalized working values unchanged for tolerance and difference calculations.
- **R10-FR-006** — Temporal tolerance. Support date or timestamp tolerances expressed in milliseconds, seconds, minutes, hours, or days. Compare after applicable normalization and timezone conversion. Accept differences at the tolerance boundary.
- **R10-FR-007** — Null comparison settings. Allow configurable null-to-null comparison for ordinary non-key values. For keyless mode, null equality must support deterministic multiset matching. Require null-to-null equality for keyless comparison in the initial release and reject settings that disable it without overriding the setting.
- **R10-FR-008** — Cell-level outcomes. Distinguish `EXACT_MATCH`, `NORMALIZED_MATCH`, `ROUNDED_MATCH`, `TOLERANCE_MATCH`, `NULL_MATCH`, `VALUE_MISMATCH`, `NULL_MISMATCH`, and `CONVERSION_ERROR` where applicable. R11 defines complete classification and aggregation. Assign exactly one primary outcome to each applicable compared cell and retain rule details under R10-BR-003.
- **R10-FR-009** — Rule explanations. For rule-based matches and mismatches, retain or derive original source and target values, normalized values when applicable, the rule applied, configured tolerance or rounding, relevant calculated difference, outcome, and a deterministic explanation. For numeric outcomes, retain or derive unrounded normalized differences and retain rounded values where relevant to explain the outcome.

## Configuration and defaults

Exact equality after applicable normalization is the default. When both numeric tolerances are configured, the default combination is ANY. Null-to-null matches by default for ordinary non-key value comparison. [Decisions 59–61](open-decisions.md#r10-product-decision-resolution) define configurable rounding, domain-specific temporal comparison and exact tolerance parameter bounds.

## Business rules

- **R10-BR-001** — Original and normalized values. Preserve original and normalized values and distinguish exact matches from matches accepted through configured rules.
- **R10-BR-002** — Relative denominator and zero. Use the absolute source value as the reference denominator. With source zero, target zero matches under relative tolerance and a nonzero target fails relative tolerance alone. Do not substitute another denominator.
- **R10-BR-003** — Nulls and errors. Null versus non-null is a mismatch. Conversion errors remain distinct from ordinary nulls. Null reconciliation keys never match. Evaluate conversion failures before null handling, and null handling before ordinary equality. When null-to-null equality is enabled, two genuine original nulls produce `NULL_MATCH` without making the pair rule-based. A null match caused by configured normalization also produces `NULL_MATCH` and contributes to a rule-based record match if no higher-priority outcome applies. When null equality is disabled, null-to-null is `NULL_MISMATCH`. For valid non-null values use the first successful outcome in this order: `EXACT_MATCH`, `NORMALIZED_MATCH`, `ROUNDED_MATCH`, `TOLERANCE_MATCH`. If none succeeds, use `VALUE_MISMATCH`. Apply only explicitly configured transformations and rules, and preserve applicable rule details for deterministic explanations. Under Report and continue, a failed ordinary comparison cell is `CONVERSION_ERROR` in its retained pair regardless of other successful cells; preserve those other applicable outcomes. Rounded equality and numeric tolerance are independent. If rounded equality fails, apply configured absolute and relative tolerance to the unrounded normalized operands. The tolerance operand stage is fixed. A preserved actual Excel error is a data quality failure even against the same error code. Null equality, normalization, exact comparison, rounding and tolerances cannot make it a match.
- **R10-BR-004** — Keys, comparison scope, and paired values. Reconciliation keys use exact equality after applicable normalization, including keys excluded from ordinary value comparison. Tolerances never apply to keys. Excluded comparison columns contribute neither ordinary cell-level mismatches nor column comparison statistics. Ordinary comparison columns in key-based and row-position modes may use compatible configured tolerances. Within R08 identical-first matching, use exact normalized comparison values to match initial occurrences. Apply configured comparison rounding and tolerances only after an unambiguous pair is established.
- **R10-BR-005** — Keyless restrictions. Use deterministic equality after applicable normalization and rounding. Numeric absolute, numeric relative, and temporal tolerances are prohibited, as is approximate equality for record occurrence groups. Valid normalized nulls participate deterministically in keyless groups. Failed conversions cannot supply null signatures. Attribute exact originals before rule-based occurrences within each valid normalized and rounded signature under R04. Attribution does not apply ordinary cell outcome rules to keyless results.
- **R10-BR-006** — Incompatible rules. Reject comparison rules incompatible with the configured type or mode, including incompatible temporal units or rules for the selected type.

## Validation and error handling

Check type and mode compatibility before applying configured rules. R04 governs execution readiness, R07 governs key validity, and R09 governs conversion error handling.

## Examples and edge cases

- `100` versus `100.50` matches at an absolute tolerance of `0.50`.
- `-100` versus `-105` has a relative difference of `5%`. At a `5%` tolerance it matches the inclusive boundary.
- `0` versus `0.01` fails relative tolerance alone, even if an absolute tolerance would pass.

### Independent rounding and absolute tolerance

All operands below are normalized working values. The configured rounding is two decimal places.

| Source | Target | Rounded values | Unrounded absolute difference | Absolute tolerance | Primary outcome |
| --- | --- | --- | --- | --- | --- |
| 100.004 | 100.013 | 100.00 and 100.01 | 0.009 | 0.009 | `TOLERANCE_MATCH` |
| 100.004 | 100.013 | 100.00 and 100.01 | 0.009 | 0.005 | `VALUE_MISMATCH` |
| 100.001 | 100.002 | 100.00 and 100.00 | 0.001 | 0.01 | `ROUNDED_MATCH` |

In the third example, rounded equality takes precedence. Numeric differences and tolerance use the unrounded normalized values.

## Acceptance criteria

- **R10-AC-001** — Exact and normalized outcomes. Compare equal values and a separate pair made equal by configured normalization alone. Verify `EXACT_MATCH` and `NORMALIZED_MATCH` respectively. For unequal ordinary values with no accepted rule, verify `VALUE_MISMATCH`. Verify original and normalized values are available. For original values already equal, configure compatible normalization, rounding, and tolerances and verify the cell remains `EXACT_MATCH`. For values made equal by normalization, configure compatible rounding and tolerances as well and verify the sole primary outcome remains `NORMALIZED_MATCH`. (R10-FR-008, R10-BR-001)
- **R10-AC-002** — Absolute tolerance boundary. Compare `100` and `100.50` at tolerance `0.50`, then increase the difference beyond `0.50`. Verify an inclusive `TOLERANCE_MATCH` at the boundary and `VALUE_MISMATCH` above it. (R10-FR-002, R10-FR-008)
- **R10-AC-003** — Relative boundary and sign. At `5%`, use `100` versus `105` and `-100` versus `-105`. Verify each computed difference is `5%` and passes. Use a value beyond the boundary and compare `80` against `100` at `22%`, then reverse the pair and verify that `25%` fails and `20%` passes. (R10-FR-003, R10-BR-002)
- **R10-AC-004** — Zero denominator. Apply relative tolerance alone to zero against zero and zero against a nonzero value. Verify the first matches and the second fails without substituting another denominator. Use an unrounded normalized nonzero source that rounds to zero and verify relative tolerance still uses the nonzero source denominator. (R10-FR-003, R10-BR-002)
- **R10-AC-005** — Combined policies. With both tolerances configured, use examples where only absolute passes, only relative passes, both pass, and neither passes. Verify acceptance when either passes under default ANY and only when both pass under ALL. With rounding enabled, use values for which rounding would change a tolerance decision. Verify both ANY and ALL evaluate their two conditions using unrounded normalized values. (R10-FR-002, R10-FR-003, R10-FR-004)
- **R10-AC-006** — Decimal rounding. Use a decimal pair that rounds to equality at the configured precision without a midpoint ambiguity. Verify `ROUNDED_MATCH`, distinguish it from exact and normalization-only matches, confirm originals are preserved, and check that removing the rounding setting removes the rounding-based match. Compare `100.001` against `100.002` using two decimal places and absolute tolerance `0.01`. Verify both rules could accept the values but the sole primary outcome is `ROUNDED_MATCH`. Verify all three independent rounding and absolute tolerance examples, including an inclusive tolerance pass and a mismatch after rounded equality fails. (R10-FR-005, R10-FR-008, R10-BR-001)
- **R10-AC-007** — Temporal tolerance. Run compatible date or timestamp fixtures across the supported units. Verify inclusive boundaries and mismatches above them after configured normalization and timezone conversion. Use an incompatible type or mode and verify rejection. (R10-FR-006, R10-BR-006)
- **R10-AC-008** — Null and conversion outcomes. Verify default `NULL_MATCH` for ordinary null-to-null and exercise the configured alternative. Verify null against non-null yields `NULL_MISMATCH`, a flagged conversion error yields `CONVERSION_ERROR` rather than a null outcome, and null reconciliation keys do not match. Verify valid normalized nulls match deterministically in keyless occurrence groups. Verify actual-null to actual-null can leave an otherwise exact pair `EXACT_MATCH`, while an empty string and literal `N/A` explicitly normalized to null result in `MATCH_WITH_RULES` if no higher priority applies. Verify disabling null equality produces `NULL_MISMATCH`, and an incompatible keyless configuration is explicitly rejected. Compare the same actual Excel error on both sides and separately compare an error with the same literal text. Verify no successful comparison under any applicable rule. (R10-FR-007, R10-FR-008, R10-BR-003, R10-BR-005)
- **R10-AC-009** — Mode restrictions and comparison stages. Verify compatible tolerances on ordinary columns in keyed and positional modes. Verify numeric and temporal tolerances cannot affect key pairing, including after excluding a selected key from ordinary value comparison. Verify the excluded key contributes no ordinary cell mismatches or comparison statistics. In R08 identical-first matching, verify rounding and absolute, relative, and temporal tolerances cannot establish initial identity and apply only after an unambiguous pair exists. Verify keyless mode still rejects those tolerances while accepting applicable deterministic rounding and equality without approximate groups. (R10-FR-001, R10-FR-005, R10-BR-004, R10-BR-005, R10-BR-006)
- **R10-AC-010** — Overrides and explanations. Configure a global rule and a different column override. Verify the appropriate rule is used for a match and a mismatch, and that each explanation includes originals, applicable normalized values, rule settings, relevant difference, and outcome consistently across repeated runs. (R10-FR-001, R10-FR-009, R10-BR-001)

## Dependencies

[R04](R04-comparison-modes.md) for modes, [R07](R07-key-selection-and-validation.md) for keys, [R08](R08-duplicate-handling.md) for identical-first matching, [R09](R09-data-normalization.md) for normalization and conversions, R11 for classification and aggregation, and R13 for discrepancy investigation.

## Future enhancements

Fuzzy string matching, custom comparison expressions, user-defined comparators, and AI-assisted comparison rules.

## Stage boundaries

Decision 53 governs null handling during identical-first matching. Verify both rounding conventions and scales, carry and exact arithmetic, temporal domain compatibility, and rejected threshold parameters under AC-002–007 and AC-009–010. R11 owns pairing, occurrence attribution and authoritative results.
