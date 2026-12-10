"""R11 headless outcomes, H-03 attribution and independent accounting oracles."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
from threading import Event

import polars as pl
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from test_paired_matching import decimal_columns, rule_settings
from test_reconciliation_preparation import apply_normalization, csv_pair

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_rules import ComparisonRules, Rounding
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
)
from diffiq.domain.execution import ExecutionFailure
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.normalization import (
    Action,
    Case,
    ColumnRules,
    GlobalRules,
    NormalizationSettings,
    NullRules,
    Override,
)
from diffiq.domain.reconciliation import ReconciliationStatus
from diffiq.domain.sources import Side
from diffiq.services import comparison_setup


def execute(setup):
    admission = setup.admit_execution()
    assert admission.plan is not None, admission.diagnostics
    return setup.reconcile_execution(admission.plan)


def result_for(setup):
    attempt = execute(setup)
    assert attempt.failure is None and attempt.result is not None, attempt.diagnostics
    return attempt.result


def test_keyless_exact_first_groups_and_original_contributors():
    setup = csv_pair(
        b"v\nAPPLE\napple\napple\nBANANA\nOrange\n", b"v\napple\nApple\nbanana\nGrapes\n"
    )
    setup.set_mode(ComparisonMode.KEYLESS)
    apply_normalization(setup, NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    result = result_for(setup)
    assert result.status is ReconciliationStatus.SUCCESS
    assert result.paired is None and result.keyless is not None
    assert result.source_records.select("record_id", "outcome", "group_id").rows() == [
        (2, "MATCH_WITH_RULES", 0),
        (3, "EXACT_MATCH", 0),
        (4, "SOURCE_ONLY", 0),
        (5, "MATCH_WITH_RULES", 1),
        (6, "SOURCE_ONLY", 2),
    ]
    assert result.target_records["outcome"].to_list() == [
        "EXACT_MATCH",
        "MATCH_WITH_RULES",
        "MATCH_WITH_RULES",
        "TARGET_ONLY",
    ]
    assert result.keyless.groups.select(
        "signature_0",
        "source_occurrences",
        "target_occurrences",
        "exact_matches",
        "rule_matches",
        "source_only",
        "target_only",
    ).rows() == [
        ("text:apple", 3, 2, 1, 1, 1, 0),
        ("text:banana", 1, 1, 0, 1, 0, 0),
        ("text:orange", 1, 0, 0, 0, 1, 0),
        ("text:grapes", 0, 1, 0, 0, 0, 1),
    ]
    counts = result.counts
    assert (counts.exact_matches, counts.rule_matches, counts.source_only, counts.target_only) == (
        1,
        2,
        2,
        1,
    )
    assert counts.compared_pairs is counts.mismatch_pairs is counts.conversion_error_pairs is None
    assert "pair_id" not in result.source_records.columns
    with pytest.raises(ValueError, match="paired"):
        result.explain_cell(0, 0)


def test_keyless_rounding_null_provenance_and_signature_error_are_separate():
    setup = csv_pair(
        b"v,tag\n1.245,a\nN/A,b\n,b\nbroken,c\n",
        b"v,tag\n1.244,a\n,b\n2,c\n",
    )
    value, _ = setup.mapping().suggestions
    setup.set_mode(ComparisonMode.KEYLESS)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    decimal_columns(setup, (value,))
    rules = setup.settings.normalization.overrides[0].rules
    normalization = setup.settings.normalization.with_column(
        Side.SOURCE,
        value.source,
        ColumnRules(
            conversion=rules.conversion,
            nulls=Override[NullRules](action=Action.OVERRIDE, value=NullRules(literals=("N/A",))),
        ),
    )
    apply_normalization(setup, normalization)
    rule_settings(setup, ComparisonRules(rounding=Rounding(scale=2)))
    result = result_for(setup)
    assert result.status is ReconciliationStatus.SUCCESS_WITH_WARNINGS
    assert result.source_records["outcome"].to_list() == [
        "MATCH_WITH_RULES",
        "SOURCE_ONLY",
        "EXACT_MATCH",
        "CONVERSION_ERROR",
    ]
    assert result.target_records["outcome"].to_list() == [
        "MATCH_WITH_RULES",
        "EXACT_MATCH",
        "TARGET_ONLY",
    ]
    assert result.source_records["eligible"].to_list() == [True, True, True, False]
    assert result.counts.source.matching_conversion_exclusions == 1
    assert result.preparation.prepared[0].diagnostic_page(value.source.internal_id, 0, 4)[
        "original"
    ].to_list() == ["broken"]


def test_keyless_full_tuple_equality_does_not_collapse_delimiter_collisions():
    setup = csv_pair(b"a,b\na:text:b,c\n", b"a,b\na,b:text:c\n")
    setup.set_mode(ComparisonMode.KEYLESS)
    result = result_for(setup)
    assert result.keyless.groups.height == 2
    assert result.source_records["outcome"].to_list() == ["SOURCE_ONLY"]
    assert result.target_records["outcome"].to_list() == ["TARGET_ONLY"]
    assert result.status is ReconciliationStatus.SUCCESS


def test_headless_counts_keep_invalid_side_only_mismatches_and_paired_errors_distinct():
    setup = csv_pair(
        b"k,v\n101,100\n102,bad\n,broken\n104,400\n105,wrong\n106,6\n",
        b"k,v\n101,100\n102,200\n104,400\n106,60\n107,70\n",
    )
    key, value = setup.mapping().suggestions
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    decimal_columns(setup, (value,))
    result = result_for(setup)
    assert result.status is ReconciliationStatus.SUCCESS_WITH_WARNINGS
    assert result.source_records["outcome"].to_list() == [
        "EXACT_MATCH",
        "CONVERSION_ERROR",
        "INVALID_KEY",
        "EXACT_MATCH",
        "SOURCE_ONLY",
        "MISMATCH",
    ]
    assert result.source_records["eligible"].to_list() == [True, True, False, True, True, True]
    counts = result.counts
    assert (
        counts.source.original,
        counts.target.original,
        counts.source.eligible,
        counts.target.eligible,
    ) == (6, 5, 5, 5)
    assert (counts.compared_pairs, counts.mismatch_pairs, counts.conversion_error_pairs) == (
        4,
        1,
        1,
    )
    assert (counts.exact_matches, counts.rule_matches, counts.source_only, counts.target_only) == (
        2,
        0,
        1,
        1,
    )
    assert counts.source.quality_excluded == 1 and counts.source.matching_conversion_exclusions == 0
    assert result.preparation.prepared[0].diagnostic_page(value.source.internal_id, 0, 3)[
        "record_id"
    ].to_list() == [3, 4, 6]

    setup.set_preparation_error_policy(PreparationErrorPolicy.STRICT)
    attempt = execute(setup)
    assert attempt.failure is ExecutionFailure.VALIDATION_FAILED and attempt.result is None
    assert attempt.preparation is not None


def test_unresolved_duplicate_reconciliation_warns_without_pairing():
    setup = csv_pair(b"k,v\na,1\na,2\n", b"k,v\na,3\n")
    key, _ = setup.mapping().suggestions
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.IDENTICAL_FIRST)
    result = result_for(setup)
    assert result.status is ReconciliationStatus.SUCCESS_WITH_WARNINGS
    assert result.counts.compared_pairs == 0
    assert (result.counts.source.quality_excluded, result.counts.target.quality_excluded) == (2, 1)
    assert dict(result.counts.source.outcomes)[RecordOutcome.DUPLICATE_UNRESOLVED] == 2
    assert "DUPLICATE_UNRESOLVED" in {item.code for item in result.diagnostics}


@pytest.mark.parametrize("mode", list(ComparisonMode))
@pytest.mark.parametrize("source,target", [(0, 0), (1, 0), (0, 1)])
def test_header_only_directions_have_warning_and_conserved_counts(mode, source, target):
    setup = csv_pair(b"k,v\n" + b"a,x\n" * source, b"k,v\n" + b"a,y\n" * target)
    configure_mode(setup, mode)
    result = result_for(setup)
    assert result.status is ReconciliationStatus.SUCCESS_WITH_WARNINGS
    assert (result.counts.source_only, result.counts.target_only) == (source, target)
    assert result.counts.compared_pairs == (None if mode is ComparisonMode.KEYLESS else 0)
    assert result.counts.exact_matches == result.counts.rule_matches == 0


def configure_mode(setup, mode):
    setup.set_mode(mode)
    if mode is ComparisonMode.KEY_BASED:
        key, _ = setup.mapping().suggestions
        setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)


@settings(max_examples=21, deadline=None)
@given(
    st.sampled_from(list(ComparisonMode)),
    st.lists(st.tuples(st.sampled_from(["a", "b"]), st.sampled_from(["x", "y"])), max_size=8),
    st.lists(st.tuples(st.sampled_from(["a", "b"]), st.sampled_from(["x", "y"])), max_size=8),
)
def test_all_mode_counts_and_attribution_are_repeatable_against_independent_oracle(
    mode, left, right
):
    def csv(rows):
        return ("k,v\n" + "".join(f"{key},{value}\n" for key, value in rows)).encode()

    setup = csv_pair(csv(left), csv(right))
    configure_mode(setup, mode)
    first, second = result_for(setup), result_for(setup)
    assert first.plan.attempt_id != second.plan.attempt_id
    assert first.counts == second.counts
    assert first.source_records.equals(second.source_records)
    assert first.target_records.equals(second.target_records)
    for originals, records in ((left, first.source_records), (right, first.target_records)):
        assert records["record_id"].to_list() == list(range(2, 2 + len(originals)))
        assert records["outcome"].is_not_null().all()
    if mode is ComparisonMode.KEYLESS:
        exact = sum((Counter(left) & Counter(right)).values())
        assert first.paired is None and first.keyless.groups.equals(second.keyless.groups)
        assert first.counts.compared_pairs is None
        assert first.counts.source_only == len(left) - exact
        assert first.counts.target_only == len(right) - exact
    elif mode is ComparisonMode.ROW_POSITION:
        exact = sum(source == target for source, target in zip(left, right))
        assert first.counts.compared_pairs == min(len(left), len(right))
        assert first.counts.mismatch_pairs == min(len(left), len(right)) - exact
        assert first.paired.pairs.equals(second.paired.pairs)
        assert first.paired.cell_codes.equals(second.paired.cell_codes)
    else:
        left_count = Counter(key for key, _ in left)
        right_count = Counter(key for key, _ in right)
        rejected = {
            key
            for key in left_count.keys() | right_count.keys()
            if max(left_count[key], right_count[key]) > 1
        }
        common = (left_count.keys() & right_count.keys()) - rejected
        exact = sum(dict(left)[key] == dict(right)[key] for key in common)
        assert first.counts.source.quality_excluded == sum(left_count[key] for key in rejected)
        assert first.counts.target.quality_excluded == sum(right_count[key] for key in rejected)
        assert first.counts.compared_pairs == len(common)
        assert first.counts.mismatch_pairs == len(common) - exact
        assert first.paired.pairs.equals(second.paired.pairs)
    assert first.counts.exact_matches == exact


def test_result_is_read_only_and_ordinary_mismatches_are_successful():
    setup = csv_pair(b"k,v\na,x\n", b"k,v\na,y\n")
    configure_mode(setup, ComparisonMode.ROW_POSITION)
    result = result_for(setup)
    assert result.status is ReconciliationStatus.SUCCESS
    assert result.counts.mismatch_pairs == 1
    records = result.source_records
    records.replace_column(1, pl.Series("record_id", [999]))
    assert result.source_records["record_id"].to_list() == [2]
    with pytest.raises(FrozenInstanceError):
        setattr(result.plan, "keys", ())


def test_reconciliation_holds_attempt_slot_and_discards_stale_matching(monkeypatch):
    setup = csv_pair(b"k,v\na,x\n", b"k,v\na,x\n")
    configure_mode(setup, ComparisonMode.ROW_POSITION)
    plan = setup.admit_execution().plan
    assert plan is not None
    entered, release = Event(), Event()
    build = comparison_setup.build_result

    def pause(*args):
        entered.set()
        assert release.wait(10)
        return build(*args)

    monkeypatch.setattr(comparison_setup, "build_result", pause)
    with ThreadPoolExecutor() as pool:
        future = pool.submit(setup.reconcile_execution, plan)
        try:
            assert entered.wait(10)
            assert setup.admit_execution().plan is None
            assert setup.reconcile_execution(plan).result is None
            setup.set_mode(ComparisonMode.KEYLESS)
            setup.set_mode(ComparisonMode.ROW_POSITION)
        finally:
            release.set()
        attempt = future.result(10)
    assert attempt.result is None and attempt.failure is ExecutionFailure.FAILED
    assert attempt.diagnostics[0].code == "STALE_EXECUTION"
    assert result_for(setup).counts.exact_matches == 1


@pytest.mark.parametrize(
    "error,code", [(MemoryError, "MATCHING_LIMIT"), (RuntimeError, "MATCHING_FAILED")]
)
def test_matching_failure_is_explicit_sanitized_and_retryable(monkeypatch, error, code):
    setup = csv_pair(b"k,v\na,x\n", b"k,v\na,x\n")
    configure_mode(setup, ComparisonMode.ROW_POSITION)

    def fail(*args):
        raise error("private cell payload")

    with monkeypatch.context() as patch:
        patch.setattr(comparison_setup, "build_result", fail)
        attempt = execute(setup)
    assert attempt.failure is ExecutionFailure.FAILED and attempt.result is None
    assert attempt.diagnostics[0].code == code
    assert "private cell payload" not in attempt.diagnostics[0].message
    assert result_for(setup).counts.exact_matches == 1


def test_secondary_failure_occurrences_do_not_inflate_record_counts():
    setup = csv_pair(b"v,w\nbad,broken\n1,2\n", b"v,w\n3,4\n1,2\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    decimal_columns(setup, setup.mapping().suggestions)
    counts = result_for(setup).counts
    assert counts.conversion_error_pairs == 1
    assert (counts.source.prepared_failure_cells, counts.source.affected_prepared_records) == (2, 1)
    assert counts.source.eligible == 2 and counts.source.quality_excluded == 0


def test_keyless_uses_post_dedup_survivors_and_attributes_induced_null_match():
    setup = csv_pair(
        b"v,tag\nAPPLE,a\nAPPLE,a\napple,a\nN/A,b\n",
        b"v,tag\napple,a\n,b\n",
    )
    value, _ = setup.mapping().suggestions
    setup.set_mode(ComparisonMode.KEYLESS)
    setup.set_deduplication(Side.SOURCE, DeduplicationConfig(enabled=True))
    apply_normalization(
        setup,
        NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)).with_column(
            Side.SOURCE,
            value.source,
            ColumnRules(
                nulls=Override[NullRules](
                    action=Action.OVERRIDE, value=NullRules(literals=("N/A",))
                ),
            ),
        ),
    )
    result = result_for(setup)
    assert result.source_records["outcome"].to_list() == [
        "SOURCE_ONLY",
        "DEDUPLICATED",
        "EXACT_MATCH",
        "MATCH_WITH_RULES",
    ]
    assert result.status is ReconciliationStatus.SUCCESS
    assert result.counts.source.deduplicated == 1 and result.counts.source.quality_excluded == 0


def test_large_duplicate_key_uses_one_to_one_occurrences():
    setup = csv_pair(b"k,v\n" + b"a,x\n" * 1500, b"k,v\n" + b"a,x\n" * 1200)
    configure_mode(setup, ComparisonMode.KEY_BASED)
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.IDENTICAL_FIRST)
    result = result_for(setup)
    assert result.counts.exact_matches == result.counts.compared_pairs == 1200
    assert result.counts.source_only == 300 and result.counts.target_only == 0
    assert result.paired.pairs["source_record_id"].to_list() == list(range(2, 1202))
    assert result.paired.pairs["target_record_id"].to_list() == list(range(2, 1202))
