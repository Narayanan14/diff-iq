# R04 — Comparison Modes

## Approval status

Approved. Implementation is In Progress. The session configuration foundation has executed evidence. Full acceptance remains Not Tested. See [R04 acceptance evidence](traceability-matrix.md#r04-comparison-setup-evidence).

## Objective

Support reconciliation scenarios with different ways of identifying and matching records between source and target.

## Scope

Define matching and eligibility by mode. R11 defines the complete result classification and aggregation.

## Functional requirements

- **R04-FR-001** — Mode selection. Support key-based, row-position, and keyless comparison.
- **R04-FR-002** — Key-based pairing and results. Allow single or composite reconciliation keys selected from valid mapped column pairs. Match by applicable normalized key values regardless of record order. Compare mapped comparison columns for paired records and identify matched, mismatched, source-only, and target-only records. Under Report and continue, a reconciliation key with a failed component conversion is unusable and its record is excluded from matching as a conversion error under R07. An ordinary comparison conversion failure retains an established pair and follows R11. Under Report and continue, a conclusively unmatched valid key keeps its side-only disposition even if an ordinary value conversion fails. Keep the failure as a secondary diagnostic and retain the unmatched record in overall-rate units.
- **R04-FR-003** — Positional pairing and results. Pair the first eligible source record with the first eligible target record after applicable preprocessing and continue in eligible ingested order. Compare mapped comparison columns for each pair. Classify remaining unpaired records as source-only or target-only according to their side. Under Report and continue, an ordinary comparison conversion failure keeps the eligible ingested position and its pair when present. The affected pair is a conversion error and later pairs retain their positional alignment. Apply the same eligible side-only disposition to trailing unmatched records with ordinary conversion failures under Report and continue.
- **R04-FR-004** — Positional alignment warning. Warn when deduplication or another preprocessing operation may change positional alignment.
- **R04-FR-005** — Keyless occurrence matching. Use the combined values of the selected mapped comparison columns. Match identical eligible occurrences after deterministic normalization and equality, including applicable rounding, without regard to record order. Report excess occurrences on their respective sides. Under Report and continue, exclude occurrences that cannot form a valid deterministic signature due to a conversion failure. Preserve original references and diagnostics, classify them as conversion errors, and match the remaining valid occurrences. Within each valid signature, attribute exact original selected-value occurrences first, with null provenance preserved. Match remaining occurrences of the same signature through rules, then classify surplus originals by side. Use deterministic original-record order to attribute equally suitable contributors without changing aggregate counts.
- **R04-FR-006** — Mode validation. Require valid mapped comparison columns for every mode. Require valid reconciliation keys only for key-based mode. Identify mode-incompatible settings explicitly and prevent unsupported rules from being applied silently.

## Configuration and defaults

Key-based comparison is the default. Under [Decision 48](open-decisions.md#decision-48--inactive-mode-specific-and-format-specific-settings), preserve genuinely inapplicable settings as dormant and revalidate them on activation. Preserve incompatible active rules with blocking diagnostics, including prohibited keyless tolerances and disabled null equality.

## Business rules

- **R04-BR-001** — Exact reconciliation keys. Use exact equality after applicable normalization for reconciliation keys. Validate keys under R07 and handle duplicate reconciliation keys under R08. Exclude comparison tolerances from key matching.
- **R04-BR-002** — Positional duplicates and lineage. Retain duplicates in row-position mode unless the user explicitly enables deduplication. Preserve original record references when preprocessing changes eligible positions.
- **R04-BR-003** — Multiset, attribution, and surplus. Preserve duplicate occurrence counts in keyless mode. Side-only outcomes are net occurrence surplus without implying a known modification or business identity. Attribution does not create ordinary paired records, mismatches, or cell-level statistics.
- **R04-BR-004** — Keyless rule restrictions. Keyless matching supports deterministic equality. Numeric and temporal tolerance-based matching are prohibited. Require null-to-null equality for selected keyless values and reject settings that disable it. Group valid normalized null values deterministically and never use failed conversions or fabricated nulls to construct comparison signatures.
- **R04-BR-005** — Mode changes. Changing comparison mode invalidates affected validation and execution readiness.

## Validation and error handling

Key-based mode requires valid reconciliation keys. Row-position and keyless modes operate without reconciliation keys. All modes require valid mapped comparison columns. Explicitly identify incompatible settings and prevent unsupported rules from being silently applied. See R04-AC-007.

## Examples and edge cases

- Source `A, A, B, C` and target `A, B, B, C` produce three matched occurrences, one source-only `A`, and one target-only `B` in keyless mode.
- With three eligible source records and two target records in row-position mode, compare the first two pairs and report the third source record as source-only.

## Acceptance criteria

- **R04-AC-001** — Key-based outcomes and order. Run a key-based fixture with an equal pair, changed pair, source-only key, and target-only key. Shuffle either side and verify the same matching and classifications for the original records. Repeat with a composite key whose individual components are nonunique. Verify key pairs come from mapped columns. (R04-FR-001, R04-FR-002, R04-BR-001)
- **R04-AC-002** — Exact key matching. Use configured normalization that makes two valid mapped keys equal, and a separate pair of normalized keys within a value tolerance but unequal. Verify only the exact normalized keys pair and any invalid or duplicate keys follow R07 and R08. With Report and continue, fail conversion of one component of a composite key. Verify its record is excluded from matching as a conversion error and cannot pair on the remaining components. Separately fail an ordinary comparison conversion and verify the established pair is retained as a conversion error. Verify a valid-key source-only or target-only record retains its primary outcome and remains eligible when an ordinary conversion fails. (R04-FR-002, R04-BR-001, R07-BR-003, R11-BR-003)
- **R04-AC-003** — Positional pairing and excess records. Run unequal-size datasets without keys and verify pairing in eligible ingested order, comparison of mapped values, and the correct side for excess records. Repeat reversing the longer side and shuffle one input to verify position affects pairing. With source values `100, ABC, 300, 400` and target values `100, 200, 300, 400` configured as Decimal, verify position 2 is a conversion-error pair and positions 1, 3 and 4 remain exactly matched under Report and continue. Extend either side with a trailing unconvertible value and verify the side-only primary disposition, eligibility, and secondary error without an alignment shift. (R04-FR-001, R04-FR-003, R11-FR-005)
- **R04-AC-004** — Positional warning and lineage. Verify that positional comparison retains exact duplicates with deduplication disabled. Enable deduplication on a fixture where eligible positions shift. Verify the warning, pairing by the new positions, and the original references for each paired record. Repeat the warning check for other preprocessing that may shift alignment. (R04-FR-003, R04-FR-004, R04-BR-002)
- **R04-AC-005** — Keyless multiset. Run the `A, A, B, C` example without keys, shuffle the inputs, and verify the three matched occurrences and both side-only counts remain consistent. Configure deterministic rounding on a numeric fixture and verify pairing follows rounded equality. Use valid normalized nulls on both sides and verify deterministic occurrence matching. Add an occurrence whose failed conversion prevents a valid signature and confirm it is excluded with a conversion-error outcome and original reference, without treating it as a null match. Verify the R11 case-normalization example yields one exact and two rule-based occurrences and stable attribution using original record order, even if working rows are traversed in a different order. (R04-FR-001, R04-FR-005, R04-BR-003, R04-BR-004, R11-FR-006, R11-BR-003, R11-BR-006)
- **R04-AC-006** — Net keyless surplus. Use a changed selected value with no offsetting occurrence and verify one source-only and one target-only surplus. Then move or exchange equal signature occurrences across positions and verify the same multiset produces no surplus. Verify there are no ordinary mismatch counts, cell statistics, or asserted original-record identities. (R04-FR-005, R04-BR-003)
- **R04-AC-007** — Mode validation and readiness. On a runnable configuration, change mode and verify affected readiness is invalidated. Verify key-based mode rejects invalid keys, row-position and keyless mode accept valid configurations without keys, every mode blocks with no valid comparison columns, and keyless mode identifies numeric and temporal tolerances as incompatible without applying them. Disable null-to-null equality in a keyless configuration. Verify validation rejects the configuration and leaves the user’s setting unchanged. (R04-FR-001, R04-BR-001, R04-BR-004, R04-BR-005, R04-FR-006)

## Dependencies

[R02](R02-data-ingestion-and-parsing.md) for lineage, [R06](R06-column-mapping.md) for mapping, [R07](R07-key-selection-and-validation.md) for keys, [R08](R08-duplicate-handling.md) for duplicates, [R09](R09-data-normalization.md) for normalization, [R10](R10-comparison-rules-and-tolerances.md) for equality, and R11 for result classification.

## Future enhancements

Fuzzy matching, approximate record matching, AI-assisted record matching, and custom matching expressions.

## Open technical decisions

Physical keyless null representation, signature implementation, and the mechanism for stable original-record tie breaking remain open. See [R11](R11-reconciliation-engine.md) for approved stage-based outcomes and remaining technical decisions.
