"""Independent R11-AC-010 and R12-AC-002/005/006 metric oracles."""

from fractions import Fraction

import pytest
from test_comparison_probe import pinned_inputs
from test_headless_reconciliation import configure_mode, result_for
from test_paired_matching import decimal_columns
from test_reconciliation_preparation import apply_normalization, csv_pair

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
)
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.normalization import Case, GlobalRules, NormalizationSettings, Role
from diffiq.domain.normalization_prepare import CellState
from diffiq.domain.reconciliation import PopulationCounts, ReconciliationCounts
from diffiq.domain.result_metrics import DuplicateCounts, MetricState, record_metrics
from diffiq.domain.sources import Side


def test_worked_reconciliation_has_independent_unit_and_coverage_denominators():
    source = PopulationCounts(10000, 9840, 100, 60, 10, 0, 0, ())
    target = PopulationCounts(9800, 9700, 50, 50, 20, 0, 0, ())
    metrics = record_metrics(
        ReconciliationCounts(source, target, 9000, 300, 340, 200, 9500, 200, 0)
    )
    assert (metrics.total_matches, metrics.overall_units) == (9300, 10040)
    assert [
        f"{float(rate.value):.2f}"
        for rate in (
            metrics.overall_rate,
            metrics.paired_rate,
            metrics.source_eligible_coverage,
            metrics.target_eligible_coverage,
            metrics.source_original_coverage,
            metrics.target_original_coverage,
        )
    ] == ["92.63", "97.89", "94.51", "95.88", "93.00", "94.90"]


def test_all_error_and_valid_cells_in_the_same_pairs_use_their_own_outcome():
    setup = csv_pair(
        b"amount,check,always\n" + b"10,ok,bad\n" * 8 + b"11,ok,bad\nwrong,ok,bad\n",
        b"amount,check,always\n" + b"10,ok,1\n" * 10,
    )
    setup.set_mode(ComparisonMode.ROW_POSITION)
    amount, _, always = setup.mapping().suggestions
    decimal_columns(setup, (amount, always))
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    result = result_for(setup)
    amount_stats, check_stats, always_stats = result.summary.columns
    assert [item.mapping.source.label for item in result.summary.columns] == [
        "amount",
        "check",
        "always",
    ]
    assert (
        amount_stats.match_rate.value,
        amount_stats.mismatch_rate.value,
        amount_stats.error_rate.value,
    ) == (80, 10, 10)
    assert dict(amount_stats.outcomes)[Outcome.VALUE_MISMATCH] == 1
    assert check_stats.match_rate.value == 100 and check_stats.error_rate.value == 0
    assert always_stats.error_rate.value == 100
    assert result.counts.conversion_error_pairs == 10 and result.counts.mismatch_pairs == 0
    quality = result.summary.source_quality
    assert (quality.active_error_cells, quality.active_error_records) == (11, 10)


def test_quality_overlap_preserves_primary_ledger_and_retained_denominators():
    setup = csv_pair(b"k,v\na,1\nb,wrong\n,broken\nc,3\nd,bad\n", b"k,v\na,1\nb,2\nc,3\n")
    key, value = setup.mapping().suggestions
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    decimal_columns(setup, (value,))
    result = result_for(setup)
    metrics, quality = result.summary.records, result.summary.source_quality
    assert metrics.overall_rate.value == 50 and metrics.paired_rate.value == Fraction(200, 3)
    assert metrics.source_eligible_coverage.value == 50
    assert metrics.source_original_coverage.value == 40
    assert metrics.target_original_coverage.value == Fraction(200, 3)
    assert quality.invalid_keys == 1 and quality.key_conversion_exclusions == 0
    assert (quality.secondary_error_cells, quality.secondary_error_records) == (2, 2)
    assert {item.disposition for item in quality.errors} == {
        "RETAINED_ERROR_PAIR",
        "INVALID_KEY",
        "SOURCE_ONLY",
    }
    assert result.counts.source.original == sum(dict(result.counts.source.outcomes).values())


def test_keyless_occurrences_and_independent_coverage():
    setup = csv_pair(
        b"v\nAPPLE\napple\napple\nBANANA\nOrange\n", b"v\napple\nApple\nbanana\nGrapes\n"
    )
    setup.set_mode(ComparisonMode.KEYLESS)
    apply_normalization(setup, NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    result = result_for(setup)
    metrics = result.summary.records
    assert result.summary.columns is None
    assert (result.counts.exact_matches, result.counts.rule_matches) == (1, 2)
    assert (
        metrics.overall_rate.value,
        metrics.source_eligible_coverage.value,
        metrics.target_eligible_coverage.value,
    ) == (50, 60, 75)
    assert metrics.paired_rate.state is MetricState.NOT_APPLICABLE
    assert metrics.ordinary_mismatches.value is None
    assert result.summary.source_quality.prepared_duplicates is None


@pytest.mark.parametrize("mode", list(ComparisonMode))
@pytest.mark.parametrize("left,right", [(0, 0), (1, 0), (0, 1)])
def test_header_only_metrics_check_each_population(mode, left, right):
    setup = csv_pair(b"k,v\n" + b"a,x\n" * left, b"k,v\n" + b"a,y\n" * right)
    configure_mode(setup, mode)
    result = result_for(setup)
    metrics = result.summary.records
    assert metrics.overall_rate.value == (0 if left or right else None)
    unmatched = metrics.overall_unmatched_rate
    assert unmatched.value == (100 if left or right else None)
    assert unmatched.state is (MetricState.DEFINED if left or right else MetricState.UNDEFINED)
    assert metrics.source_original_coverage.value == (0 if left else None)
    assert metrics.target_eligible_coverage.value == (0 if right else None)
    assert metrics.paired_rate.state is (
        MetricState.NOT_APPLICABLE if mode is ComparisonMode.KEYLESS else MetricState.UNDEFINED
    )
    if result.summary.columns is not None:
        assert all(
            item.error_rate.state is MetricState.UNDEFINED for item in result.summary.columns
        )


def test_all_excluded_eligible_population_preserves_defined_original_zero():
    setup = csv_pair(b"k,v\n,x\n", b"k,v\n")
    configure_mode(setup, ComparisonMode.KEY_BASED)
    result = result_for(setup)
    assert result.summary.records.overall_rate.state is MetricState.UNDEFINED
    assert result.summary.records.overall_unmatched_rate.state is MetricState.UNDEFINED
    assert result.summary.records.source_original_coverage.value == 0
    assert result.summary.source_quality.invalid_keys == 1


def test_duplicate_and_deduplication_accounting_preserve_stage_and_side():
    setup = csv_pair(b"k,v\na,1\na,1\na,2\nb,3\n", b"k,v\na,1\nb,3\n")
    configure_mode(setup, ComparisonMode.KEY_BASED)
    setup.set_deduplication(Side.SOURCE, DeduplicationConfig(enabled=True))
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.EXCLUDE)
    result = result_for(setup)
    quality = result.summary.source_quality
    assert quality.deduplication_duplicates == DuplicateCounts(1, 2, 1)
    assert quality.prepared_duplicates == DuplicateCounts(1, 2, 1)
    assert quality.duplicate_exclusions == 2
    assert result.summary.target_quality.duplicate_exclusions == 1
    assert result.counts.source.deduplicated == 1 and result.counts.source.eligible == 1
    assert result.summary.records.overall_unmatched_rate.value == 0
    assert result.summary.records.overall_unmatched_rate.denominator == 1


def test_excel_error_active_and_excluded_only_are_separate():
    _, _, setup, amount, _ = pinned_inputs()
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    active = result_for(setup).summary.target_quality
    assert active.excel_error_cells == active.primary_excel_error_records == 1
    assert any(
        item.role is Role.COMPARISON and item.kind is CellState.EXCEL_ERROR and item.primary_role
        for item in active.errors
    )
    setup.save_mapping(amount, replacing=amount, compare=False)
    excluded = result_for(setup).summary.target_quality
    assert excluded.excel_error_cells == excluded.secondary_excel_error_records == 1
    assert excluded.active_error_records == excluded.primary_excel_error_records == 0
    assert excluded.errors[0].role is None


@pytest.mark.parametrize("mode", [ComparisonMode.KEY_BASED, ComparisonMode.KEYLESS])
def test_matching_conversion_exclusions_preserve_mode_specific_primary_reason(mode):
    setup = csv_pair(b"k,v\n1,x\nbad,y\n", b"k,v\n1,x\n")
    configure_mode(setup, mode)
    key, _ = setup.mapping().suggestions
    decimal_columns(setup, (key,))
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    result = result_for(setup)
    quality = result.summary.source_quality
    keyed = mode is ComparisonMode.KEY_BASED
    assert quality.invalid_keys == 0
    assert quality.key_conversion_exclusions == int(keyed)
    assert quality.signature_conversion_exclusions == int(not keyed)
    assert result.counts.source.eligible == 1 and result.counts.source.quality_excluded == 1
    assert result.summary.records.source_original_coverage.value == 50
    assert result.summary.records.overall_rate.value == 100
    assert any(
        item.primary_role and item.role is (Role.KEY if keyed else Role.COMPARISON)
        for item in quality.errors
    )
