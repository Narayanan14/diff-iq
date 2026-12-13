"""R13 query oracles over several pages, all relevant modes and retained executions."""

from dataclasses import replace
from fractions import Fraction

import pytest
from test_headless_reconciliation import result_for
from test_paired_matching import decimal_columns
from test_reconciliation_preparation import apply_normalization, csv_pair

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.duplicates import DeduplicationConfig, DuplicateBasis, ResidualDuplicatePolicy
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.normalization import Case, GlobalRules, NormalizationSettings
from diffiq.domain.sources import Side
from diffiq.services.investigation_evidence import RecordFields
from diffiq.services.investigation_queries import (
    Category,
    EntryKind,
    GroupKind,
    GroupSelection,
    InvestigationQuery,
    ResultScope,
    SortBy,
    investigation_page,
    scoped_relation,
)


def query_result(result, category, *, limit=25, offset=0, **filters):
    return investigation_page(
        result,
        ResultScope(result.plan.attempt_id, InvestigationQuery(category, **filters)),
        offset,
        limit,
    )


def test_full_population_numeric_filters_exact_sort_and_scope_provenance():
    setup = csv_pair(
        b"id,amount,tag\n1,100000000000000000.000,a\n2,5,a\n3,0,a\n4,0,a\n5,0,a\n",
        b"id,amount,tag\n1,100000000000000000.002,a\n2,1,b\n3,0.001,a\n4,0.009,a\n5,0,a\n",
    )
    key, amount, _ = setup.mapping().suggestions
    setup.save_mapping(key, replacing=key, compare=False)
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    decimal_columns(setup, (amount,))
    result = result_for(setup)
    before = result.summary
    page = query_result(
        result,
        Category.COLUMN,
        column=amount,
        cell_outcome=Outcome.VALUE_MISMATCH,
        min_mismatches=1,
        max_mismatches=1,
        min_difference=Fraction(1, 1000),
        max_difference=Fraction(1, 100),
        sort=SortBy.MAGNITUDE,
        limit=1,
        offset=1,
    )
    assert page.total == 3
    assert [(row.source_id, row.target_id, row.signed_difference) for row in page.entries] == [
        (2, 2, Fraction(1, 500))
    ]
    assert scoped_relation(result, page.scope)["source_id"].to_list() == [4, 2, 5]
    found = query_result(result, Category.ALL, search="6", limit=1)
    assert [(row.source_id, row.target_id) for row in found.entries] == [(6, 6)]
    assert query_result(result, Category.MISMATCH, search="not-present").total == 0
    assert result.summary is before
    with pytest.raises(ValueError, match="100"):
        query_result(result, Category.ALL, limit=101)


def test_integer_projection_filters_fractional_bounds_and_leaves_null_difference_inapplicable():
    setup = csv_pair(b"v,other\n2,x\n2,x\n,x\n2,x\n", b"v,other\n0,x\n3,x\n6,x\n2,x\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    column, _ = setup.mapping().suggestions
    decimal_columns(setup, (column,))
    result = result_for(setup)
    page = query_result(
        result,
        Category.COLUMN,
        column=column,
        min_difference=Fraction(-3, 2),
        max_difference=Fraction(1, 2),
        sort=SortBy.MAGNITUDE,
    )
    assert [(entry.source_id, entry.signed_difference) for entry in page.entries] == [(5, 0)]
    page = query_result(result, Category.COLUMN, column=column, sort=SortBy.MAGNITUDE)
    assert [entry.signed_difference for entry in page.entries] == [0, 1, -2, None]


def test_duplicate_keys_resolve_all_originals_and_dedup_survivors_remain_independent():
    setup = csv_pair(
        b"id,v\n1,same\n1,same\n4,a\n4,b\n2,two\n10,ten\n,none\n",
        b"id,v\n1,same\n4,x\n2,two\n10,ten\n",
    )
    key, _ = setup.mapping().suggestions
    setup.save_mapping(key, replacing=key, compare=False)
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.EXCLUDE)
    setup.set_deduplication(
        Side.SOURCE, DeduplicationConfig(enabled=True, basis=DuplicateBasis.EXACT)
    )
    decimal_columns(setup, (key,))
    result = result_for(setup)
    duplicates = query_result(result, Category.DUPLICATE_EXCLUDED)
    assert duplicates.total == 3
    members = query_result(
        result, Category.ORIGINALS, group=GroupSelection(GroupKind.DUPLICATE, 4, Side.SOURCE)
    )
    assert {row.source_id for row in members.entries if row.source_id} == {4, 5}
    assert {row.target_id for row in members.entries if row.target_id} == {3}
    assert all(row.kind is EntryKind.ORIGINAL for row in members.entries)
    audit = query_result(result, Category.DEDUPLICATION)
    assert {(entry.source_id, entry.outcome) for entry in audit.entries} == {
        (2, RecordOutcome.EXACT),
        (3, RecordOutcome.DEDUPLICATED),
    }
    assert [
        entry.source_id for entry in query_result(result, Category.EXACT, sort=SortBy.KEY).entries
    ] == [2, 6, 7]
    invalid = query_result(result, Category.INVALID_KEY)
    assert invalid.entries[0].source_id == 8


def test_keyless_group_contributors_search_and_mode_fence():
    setup = csv_pair(
        b"v\nAPPLE\napple\napple\nBANANA\nOrange\n", b"v\napple\nApple\nbanana\nGrapes\n"
    )
    setup.set_mode(ComparisonMode.KEYLESS)
    apply_normalization(setup, NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    result = result_for(setup)
    page = query_result(result, Category.UNMATCHED, search="4", side=Side.SOURCE)
    (entry,) = page.entries
    assert entry.kind is EntryKind.SIGNATURE and entry.matching_contributors == 1
    assert (
        entry.source_occurrences,
        entry.target_occurrences,
        entry.exact_matches,
        entry.rule_matches,
    ) == (3, 2, 1, 1)
    group = GroupSelection(GroupKind.SIGNATURE, entry.reference)
    contributors = query_result(result, Category.ORIGINALS, group=group, offset=1, limit=3)
    assert contributors.total == 5 and len(contributors.entries) == 3
    all_contributors = query_result(result, Category.ORIGINALS, group=group)
    assert {(row.source_id, row.outcome) for row in all_contributors.entries if row.source_id} == {
        (2, RecordOutcome.RULES),
        (3, RecordOutcome.EXACT),
        (4, RecordOutcome.SOURCE_ONLY),
    }
    with pytest.raises(ValueError, match="unavailable"):
        query_result(result, Category.MISMATCH)


def test_session_authentication_staleness_and_replacement():
    setup = csv_pair(b"v\na\nb\n", b"v\na\nc\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.execute_reconciliation(setup.review_execution().basis)
    first = setup.retained_result()
    scope = ResultScope(first.execution_id, InvestigationQuery(Category.MISMATCH))
    assert setup.investigate(scope).entries[0].source_id == 3
    other = csv_pair(b"v\na\n", b"v\nb\n")
    with pytest.raises(ValueError, match="unavailable"):
        other.investigate(scope)
    setup.set_mode(ComparisonMode.KEYLESS)
    assert not setup.retained_result().current
    assert setup.investigate(scope).entries[0].source_id == 3
    original = setup.inspect_original_fields(
        first.execution_id, Side.SOURCE, 3, RecordFields.ORIGINAL
    )
    assert original.items[0].operand.original.value == "b"
    setup.execute_reconciliation(setup.review_execution().basis)
    with pytest.raises(ValueError, match="unavailable"):
        setup.investigate(scope)
    second = setup.retained_result()
    assert setup.clear_session(confirmed=True)
    with pytest.raises(ValueError, match="unavailable"):
        setup.investigate(replace(scope, execution_id=second.execution_id))
