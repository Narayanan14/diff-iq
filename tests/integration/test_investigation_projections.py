"""R13-AC-002–010 checks for corrective projections through the session service."""

from fractions import Fraction
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import polars as pl
import pytest
from test_comparison_probe import pinned_inputs
from test_paired_matching import decimal_columns, rule_settings
from test_reconciliation_preparation import apply_normalization, csv_pair

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.comparison_rules import ComparisonRules, Rounding
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    OrderColumn,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
    Retention,
    column_choices,
)
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.mapping import ColumnPair
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.normalization import (
    Action,
    Case,
    ColumnRules,
    GlobalRules,
    NormalizationSettings,
    NullRules,
    Override,
    Role,
)
from diffiq.domain.paired_matching import CELL_OUTCOMES, PairedEvidence
from diffiq.domain.result_metrics import MetricState, column_metrics
from diffiq.domain.sources import Side
from diffiq.services.investigation_evidence import VALUE_WINDOW, RecordFields
from diffiq.services.investigation_originals import (
    DiagnosticQuery,
    DuplicateQuery,
    DuplicateStatus,
    OccurrenceQuery,
    OccurrenceView,
    OriginalQuery,
    OriginalView,
)
from diffiq.services.investigation_pairs import (
    CellRow,
    PairQuery,
    PairRow,
    PairView,
    ProjectionScope,
)
from diffiq.services.investigation_queries import SortBy


def publish(setup):
    setup.execute_reconciliation(setup.review_execution().basis)
    published = setup.retained_result()
    assert published is not None, setup.execution_state
    return published


def test_cross_mapping_scope_preserves_normalized_composite_keys_and_duplicate_pairs():
    setup = csv_pair(
        b"id,region,note,old_name\n AcMe ,E,x,A\nacme,e,keep,keep\nz,w,last,extra\n",
        b"id,region,note,new_name\nacme,e,keep,keep\nACME,E,y,B\nz,w,last,changed\n",
    )
    identity, region, note = setup.mapping().suggestions
    source = column_choices(setup._ingestion.get(Side.SOURCE).dataset)
    target = column_choices(setup._ingestion.get(Side.TARGET).dataset)
    renamed = ColumnPair(
        source[3],
        target[3],
    )
    setup.save_mapping(renamed)
    for key in (identity, region):
        setup.save_mapping(key, replacing=key, compare=False)
    setup.set_keys((identity, region), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.IDENTICAL_FIRST)
    apply_normalization(
        setup, NormalizationSettings(defaults=GlobalRules(trim=True, case=Case.LOWER))
    )
    published = publish(setup)

    scope = ProjectionScope(published.execution_id, PairQuery(PairView.MISMATCHES))
    first = setup.investigate_pairs(scope, limit=1)
    second = setup.investigate_pairs(scope, offset=1, limit=1)
    third = setup.investigate_pairs(scope, offset=2, limit=1)
    assert first.scope == second.scope == third.scope
    assert first.total == second.total == third.total == 3
    assert (first.page_range, second.page_range, third.page_range) == ((1, 1), (2, 2), (3, 3))
    first_cell, renamed_cell, last_cell = (page.items[0] for page in (first, second, third))
    assert all(isinstance(cell, CellRow) for cell in (first_cell, renamed_cell, last_cell))
    assert first_cell.mapping == note and renamed_cell.mapping == last_cell.mapping == renamed
    assert first_cell.pair_id == renamed_cell.pair_id != last_cell.pair_id
    assert (renamed_cell.pair.source.record_id, renamed_cell.pair.target.record_id) == (2, 3)
    first_key, second_key = renamed_cell.pair.keys
    assert first_key.source.original.text == " AcMe " and first_key.target.original.text == "ACME"
    assert first_key.source.prepared.text == first_key.target.prepared.text == "acme"
    assert second_key.source.prepared.text == second_key.target.prepared.text == "e"
    assert renamed_cell.source.original.text == "A" and renamed_cell.target.prepared.text == "b"
    (detail,) = setup.inspect_column(published.execution_id, renamed, (renamed_cell.pair_id,)).items
    assert detail.outcome is renamed_cell.outcome is Outcome.VALUE_MISMATCH

    records = setup.investigate_pairs(
        ProjectionScope(
            published.execution_id,
            PairQuery(
                PairView.RECORDS,
                mappings=(renamed,),
                min_mismatches=1,
                sort=SortBy.MISMATCHES,
                descending=True,
            ),
        )
    )
    assert records.total == 2 and all(isinstance(row, PairRow) for row in records.items)
    assert [
        (row.mismatches, row.compared, row.matched, row.error_cells) for row in records.items
    ] == [(2, 2, 0, 0), (1, 2, 1, 0)]
    assert records.items[0].mismatched_mappings == (note, renamed)
    last = setup.investigate_pairs(
        ProjectionScope(
            published.execution_id,
            PairQuery(
                PairView.MISMATCHES,
                search="z",
                mappings=(renamed,),
                target_record=4,
                sort=SortBy.KEY,
            ),
        )
    )
    assert last.items == (last_cell,)
    assert setup.retained_result() == published

    duplicates = setup.investigate_duplicates(
        ProjectionScope(published.execution_id, DuplicateQuery(search="acme"))
    )
    (group,) = duplicates.items
    assert group.status is DuplicateStatus.RESOLVED
    assert (group.source_occurrences, group.target_occurrences, group.paired_count) == (2, 2, 2)
    assert (group.identical_first, group.unambiguous_residual, group.unresolved) == (1, 1, 0)
    contributors = setup.investigate_originals(
        ProjectionScope(
            published.execution_id,
            OriginalQuery(OriginalView.DUPLICATE_CONTRIBUTORS, duplicate=group.reference),
        )
    )
    assert contributors.total == 4
    assert len({row.pair_id for row in contributors.items}) == 2


def test_rule_audit_includes_ordinary_rules_and_normalization_induced_null():
    setup = csv_pair(
        b"amount,other,nullable\n01,X,\n1.001,x,N/A\n100.004,x,\nBAD,x,\n",
        b"amount,other,nullable\n1,x,\n1.002,x,\n100.013,x,\n10,y,\n",
    )
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    amount, other, nullable = setup.mapping().suggestions
    normalization = NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)).with_column(
        Side.SOURCE,
        nullable.source,
        ColumnRules(nulls=Override(action=Action.OVERRIDE, value=NullRules(literals=("N/A",)))),
    )
    decimal_columns(setup, (amount,), normalization)
    rule_settings(setup, ComparisonRules(absolute="0.009", rounding=Rounding(scale=2)))
    result = publish(setup)
    rules = setup.investigate_pairs(ProjectionScope(result.execution_id, PairQuery(PairView.RULES)))
    assert [(row.mapping, row.outcome, row.pair.comparison_position) for row in rules.items] == [
        (amount, Outcome.NORMALIZED, 1),
        (other, Outcome.NORMALIZED, 1),
        (amount, Outcome.ROUNDED, 2),
        (nullable, Outcome.NULL, 2),
        (amount, Outcome.TOLERANCE, 3),
    ]
    assert all(row.pair.keys == () for row in rules.items)
    mismatch = setup.investigate_pairs(
        ProjectionScope(result.execution_id, PairQuery(PairView.MISMATCHES))
    )
    assert [(row.mapping, row.pair.source.location.record) for row in mismatch.items] == [
        (other, 5)
    ]
    error_pair = setup.investigate_pairs(
        ProjectionScope(
            result.execution_id, PairQuery(PairView.RECORDS, outcome=RecordOutcome.ERROR)
        )
    ).items[0]
    assert (
        error_pair.compared,
        error_pair.matched,
        error_pair.error_cells,
        error_pair.mismatches,
    ) == (3, 1, 1, 1)


def test_quality_overlap_and_complete_one_sided_details():
    setup = csv_pair(
        b"k,region,amount,other\na,e,1,1\nb,e,wrong,no\n,South,broken,no\nc,e,3,3\nd,e,bad,4\n",
        b"k,region,amount,other\na,e,1,1\nb,e,2,2\nc,e,3,3\ne,e,5,5\n",
    )
    key, region, amount, other = setup.mapping().suggestions
    setup.set_keys((key, region), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    setup.set_deduplication(
        Side.SOURCE,
        DeduplicationConfig(enabled=True, basis=DuplicateBasis.KEY, key=(amount.source,)),
    )
    decimal_columns(setup, (amount, other))
    result = publish(setup)
    invalid = setup.investigate_originals(
        ProjectionScope(
            result.execution_id, OriginalQuery(OriginalView.INVALID_KEYS, search="South")
        )
    )
    (row,) = invalid.items
    assert row.reference.record_id == 4 and row.keys[1].source.original.text == "South"
    assert row.key_issues[0].column == key.source and "null" in row.key_issues[0].reason
    diagnostics = setup.investigate_diagnostics(
        ProjectionScope(result.execution_id, DiagnosticQuery()), limit=2
    )
    assert (diagnostics.page.total, diagnostics.affected_records, diagnostics.page.page_range) == (
        5,
        3,
        (1, 2),
    )
    (conversion, _) = diagnostics.page.items
    assert {Role.COMPARISON, Role.DEDUP_KEY} <= set(conversion.roles)
    assert conversion.primary_roles == (Role.COMPARISON,)
    assert conversion.column == amount.source and conversion.expected_type == "Decimal"
    detail = setup.inspect_diagnostic(result.execution_id, Side.SOURCE, 3, conversion.column)
    assert detail.operand.original.value == "wrong" and detail.primary_error
    remainder = setup.investigate_diagnostics(diagnostics.page.scope, offset=2, limit=10)
    assert [row.record_outcome for row in remainder.page.items] == [
        RecordOutcome.INVALID_KEY,
        RecordOutcome.INVALID_KEY,
        RecordOutcome.SOURCE_ONLY,
    ]
    assert not any(row.primary_roles for row in remainder.page.items)
    unmatched = setup.investigate_originals(
        ProjectionScope(result.execution_id, OriginalQuery(OriginalView.UNMATCHED))
    )
    assert [(row.reference.side, row.reference.record_id) for row in unmatched.items] == [
        (Side.SOURCE, 6),
        (Side.TARGET, 5),
    ]
    fields = setup.inspect_original_fields(
        result.execution_id,
        Side.SOURCE,
        6,
        RecordFields.ORIGINAL,
        visible_columns=(other.source, region.source),
    )
    assert [(x.operand.column, x.operand.prepared_value) for x in fields.items] == [
        (other.source, "4"),
        (region.source, "e"),
    ]
    assert unmatched.items[0].keys[0].target is None
    unmatched_rate = result.summary.records.overall_unmatched_rate
    assert (unmatched_rate.value, unmatched_rate.numerator, unmatched_rate.denominator) == (
        40,
        2,
        5,
    )
    assert setup.retained_result() == result


def test_keyless_surplus_search_uses_attributed_surplus_and_keeps_group_rule_evidence():
    setup = csv_pair(
        b"v\nAPPLE\napple\napple\nBANANA\nOrange\n", b"v\napple\nApple\nbanana\nGrapes\n"
    )
    setup.set_mode(ComparisonMode.KEYLESS)
    apply_normalization(setup, NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    result = publish(setup)

    def groups(view, **kwargs):
        return setup.investigate_occurrences(
            ProjectionScope(result.execution_id, OccurrenceQuery(view, **kwargs))
        )

    rule_groups = groups(OccurrenceView.RULES)
    assert sum(row.rule_matches for row in rule_groups.items) == 2
    assert groups(OccurrenceView.SURPLUS, side=Side.SOURCE, search="3").total == 0
    (surplus,) = groups(OccurrenceView.SURPLUS, side=Side.SOURCE, search="4").items
    assert (
        surplus.source_surplus,
        surplus.target_surplus,
        surplus.exact_matches,
        surplus.rule_matches,
    ) == (1, 0, 1, 1)
    contributors = setup.investigate_originals(
        ProjectionScope(
            result.execution_id,
            OriginalQuery(OriginalView.SURPLUS_CONTRIBUTORS, group_id=surplus.group_id),
        )
    )
    assert contributors.total == 1 and contributors.items[0].reference.record_id == 4
    assert contributors.items[0].pair_id is None and not contributors.items[0].keys
    assert (
        setup.inspect_signature(result.execution_id, surplus.group_id)
        .items[0][1]
        .endswith(":apple")
    )
    assert result.summary.records.overall_unmatched_rate.value == 50
    with pytest.raises(ValueError, match="unavailable"):
        setup.investigate_pairs(
            ProjectionScope(result.execution_id, PairQuery(PairView.MISMATCHES))
        )


def test_retained_typed_excel_diagnostic_details_and_unrelated_session_fence():
    _, _, setup, amount, _ = pinned_inputs()
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    result = publish(setup)
    scope = ProjectionScope(result.execution_id, DiagnosticQuery(side=Side.TARGET))
    (row,) = setup.investigate_diagnostics(scope).page.items
    assert row.value.original.text == "#N/A" and "Excel" in row.reason
    assert row.reference.location.worksheet_row == 5
    detail = setup.inspect_diagnostic(
        result.execution_id, Side.TARGET, row.reference.record_id, amount.target
    )
    assert detail.location.cell == f"{chr(64 + amount.target.position)}5"
    other = csv_pair(b"v\na\n", b"v\nb\n")
    with pytest.raises(ValueError, match="unavailable"):
        other.investigate_diagnostics(scope)
    with pytest.raises(ValueError, match="unavailable"):
        setup.investigate_diagnostics(ProjectionScope(uuid4(), DiagnosticQuery()))
    with pytest.raises(ValueError, match="100"):
        setup.investigate_diagnostics(scope, limit=101)


def test_long_mismatch_preview_retains_complete_original_and_prepared_windows():
    original = "X" * 280_000 + "end"
    setup = csv_pair(f"v\n{original}\n".encode(), b"v\nother\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    apply_normalization(setup, NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    result = publish(setup)
    (row,) = setup.investigate_pairs(
        ProjectionScope(result.execution_id, PairQuery(PairView.MISMATCHES))
    ).items
    assert row.source.original.has_more and row.source.prepared.has_more
    assert row.source.original.characters == row.source.prepared.characters == len(original)
    for prepared, expected in ((False, original), (True, original.lower())):
        values = [
            setup.inspect_value_window(
                result.execution_id,
                Side.SOURCE,
                row.pair.source.record_id,
                row.mapping.source.internal_id,
                prepared_value=prepared,
                offset=offset,
            )
            for offset in range(0, len(original), VALUE_WINDOW)
        ]
        assert "".join(value.text for value in values) == expected


def test_25000_cell_percentage_display_preserves_authoritative_boundaries(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "app"))
    from metric_format import format_percentage

    setup = csv_pair(b"v\nx\n", b"v\ny\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    result = publish(setup)
    exact = CELL_OUTCOMES.index(Outcome.EXACT)
    mismatch = CELL_OUTCOMES.index(Outcome.VALUE_MISMATCH)
    codes = pl.DataFrame({"column_0": [exact] * 24_999 + [mismatch]}, schema={"column_0": pl.UInt8})
    mapping = result.rules[0][0]
    (stats,) = column_metrics(PairedEvidence(pl.DataFrame(), codes), (mapping,))
    assert stats.match_rate.value == Fraction(24999, 250)
    assert stats.mismatch_rate.value == Fraction(1, 250)
    assert format_percentage(stats.match_rate.value) == "99.996%"
    assert format_percentage(stats.mismatch_rate.value) == "0.004%"
    assert format_percentage(stats.error_rate.value) == "0.00%"
    assert format_percentage(100) == "100.00%"
    assert format_percentage(None) == "N/A"
    assert format_percentage(Fraction(1, 10**10)) == "<0.000001%"
    assert format_percentage(100 - Fraction(1, 10**10)) == ">99.999999%"
    assert stats.error_rate.state is MetricState.DEFINED


def test_consolidated_dense_workload_and_large_group_projection():
    # All ten ordinary columns differ for every keyed pair. The same originals form one
    # 50,000-member occurrence group when only the constant group column is compared.
    size = 25_000
    header = "id,group," + ",".join(f"v{index}" for index in range(9)) + "\n"
    left = ",left" * 9
    right = ",right" * 9
    source = (header + "".join(f"K{row:05},SOURCE{left}\n" for row in range(size))).encode()
    target = (header + "".join(f"K{row:05},TARGET{right}\n" for row in range(size))).encode()
    setup = csv_pair(source, target)
    key, group, *values = setup.mapping().suggestions
    setup.save_mapping(key, replacing=key, compare=False)
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    result = publish(setup)

    scope = ProjectionScope(result.execution_id, PairQuery(PairView.MISMATCHES))
    start = perf_counter()
    first = setup.investigate_pairs(scope)
    initial = perf_counter() - start
    start = perf_counter()
    last = setup.investigate_pairs(scope, offset=249_975)
    later = perf_counter() - start
    assert first.total == last.total == 250_000
    assert first.page_range == (1, 25) and last.page_range == (249_976, 250_000)
    final = last.items[-1]
    assert (final.pair.source.record_id, final.pair.target.record_id) == (25_001, 25_001)
    assert final.mapping == values[-1] and final.outcome is Outcome.VALUE_MISMATCH
    start = perf_counter()
    sorted_scope = ProjectionScope(
        result.execution_id,
        PairQuery(
            PairView.MISMATCHES, mappings=(group, values[-1]), sort=SortBy.KEY, descending=True
        ),
    )
    ordered = setup.investigate_pairs(sorted_scope, limit=3)
    sorted_time = perf_counter() - start
    assert ordered.total == 50_000
    assert [row.pair.keys[0].source.prepared.text for row in ordered.items] == [
        "K24999",
        "K24999",
        "K24998",
    ]
    assert setup.retained_result() == result

    setup.set_mode(ComparisonMode.KEYLESS)
    for pair in values:
        setup.save_mapping(pair, replacing=pair, compare=False)
    apply_normalization(
        setup,
        NormalizationSettings(
            defaults=GlobalRules(
                nulls=NullRules(literals=("SOURCE", "TARGET")),
            )
        ),
    )
    result = publish(setup)
    group_scope = ProjectionScope(result.execution_id, OccurrenceQuery(OccurrenceView.RULES))
    start = perf_counter()
    (occurrence,) = setup.investigate_occurrences(group_scope).items
    group_time = perf_counter() - start
    assert (occurrence.source_occurrences, occurrence.target_occurrences) == (size, size)
    assert occurrence.rule_matches == size
    contributor_scope = ProjectionScope(
        result.execution_id,
        OriginalQuery(OriginalView.OCCURRENCE_CONTRIBUTORS, group_id=occurrence.group_id),
    )
    start = perf_counter()
    contributors = setup.investigate_originals(contributor_scope, offset=49_975)
    contributor_time = perf_counter() - start
    assert contributors.total == 50_000 and contributors.items[-1].reference.record_id == 25_001
    assert contributors.items[-1].outcome is RecordOutcome.RULES
    print(
        f"Consolidated keyed CSV 25,000 x 11, 250,000 mismatched cells: first={initial:.4f}s "
        f"last={later:.4f}s, descending key sort (two columns)={sorted_time:.4f}s. "
        f"Keyless 50,000 contributors: group={group_time:.4f}s last={contributor_time:.4f}s."
    )


@pytest.mark.parametrize(
    "policy,status",
    [
        (ResidualDuplicatePolicy.EXCLUDE, DuplicateStatus.EXCLUDED),
        (ResidualDuplicatePolicy.IDENTICAL_FIRST, DuplicateStatus.UNRESOLVED),
    ],
)
def test_duplicate_issues_keep_contributors_without_fabricated_pairs(policy, status):
    setup = csv_pair(b"k,v\na,1\na,2\n", b"k,v\na,3\na,4\n")
    key, _ = setup.mapping().suggestions
    setup.save_mapping(key, replacing=key, compare=False)
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_residual_duplicate_policy(policy)
    result = publish(setup)
    (group,) = setup.investigate_duplicates(
        ProjectionScope(result.execution_id, DuplicateQuery(status=status))
    ).items
    assert (group.source_occurrences, group.target_occurrences, group.paired_count) == (2, 2, 0)
    assert (group.excluded, group.unresolved) == (
        (4, 0) if status is DuplicateStatus.EXCLUDED else (0, 4)
    )
    rows = setup.investigate_originals(
        ProjectionScope(
            result.execution_id,
            OriginalQuery(OriginalView.DUPLICATE_CONTRIBUTORS, duplicate=group.reference),
        )
    )
    assert rows.total == 4 and all(row.pair_id is None for row in rows.items)


def test_positional_deduplication_audit_and_execution_provenance_are_retained():
    setup = csv_pair(b"k,rank,v\na,1,removed\na,2,kept\n", b"k,rank,v\na,2,kept\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    key, order, _ = setup.mapping().suggestions
    strategy = DeduplicationConfig(
        enabled=True,
        basis=DuplicateBasis.KEY,
        key=(key.source,),
        retention=Retention.ORDERED,
        order=(OrderColumn(order.source, descending=True),),
    )
    setup.set_deduplication(Side.SOURCE, strategy)
    result = publish(setup)
    rows = setup.investigate_originals(
        ProjectionScope(
            result.execution_id,
            OriginalQuery(OriginalView.DEDUPLICATION, side=Side.SOURCE, group_id=1),
        )
    )
    removed, retained = rows.items
    assert removed.deduplication.removed and removed.deduplication.reason == "DUPLICATE_REMOVED"
    assert removed.deduplication.retained_record_id == retained.reference.record_id == 3
    assert retained.reference.location.record == 3 and retained.working_position == 1
    assert retained.pair_id is not None and removed.pair_id is None
    order_value = setup.inspect_original_fields(
        result.execution_id,
        Side.SOURCE,
        3,
        RecordFields.DEDUPLICATION,
        visible_columns=(order.source,),
    ).items[0]
    assert order_value.operand.original.value == "2"
    assert result.settings.duplicates.source.effective == strategy
    assert result.source.filename.endswith(".csv") and len(result.source.sha256) == 64
    assert setup.retained_result(execution_id=result.execution_id) == result
    assert result.summary.records.overall_unmatched_rate.value == 0
