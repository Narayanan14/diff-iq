"""Decision 64, R12-AC-007–009 and R11-AC-001/011/012."""

from dataclasses import replace
from decimal import Decimal
from io import BytesIO

import pytest
from openpyxl import Workbook
from test_comparison_setup import _ingest
from test_dataset_ingestion import make_session
from test_headless_reconciliation import configure_mode
from test_paired_matching import decimal_columns
from test_reconciliation_application import execute
from test_reconciliation_preparation import apply_normalization, csv_pair

from diffiq.domain import reconciliation
from diffiq.domain.acceptance import Criterion, CriterionOutcome, Verdict
from diffiq.domain.acceptance_config import AcceptanceConfig, AcceptanceMode
from diffiq.domain.comparison import CheckStatus, ComparisonMode
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    OrderColumn,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
    Retention,
)
from diffiq.domain.execution import ExecutionFailure
from diffiq.domain.normalization import (
    Case,
    ColumnRules,
    GlobalRules,
    NormalizationSettings,
    NumericRules,
)
from diffiq.domain.reconciliation import ReconciliationStatus
from diffiq.domain.result_metrics import MetricState
from diffiq.domain.sources import Side, SourceFormat
from diffiq.ingestion.delimited_parser import parse_delimited
from diffiq.ingestion.excel_parser import parse_excel
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.dataset_ingestion import DatasetIngestion
from diffiq.services.ingestion_contracts import ExcelErrorPolicy, ExcelSettings


def apply(setup, settings):
    setup.stage_acceptance(settings)
    setup.apply_acceptance()


def evaluate(setup, settings):
    apply(setup, settings)
    state = execute(setup)
    assert isinstance(state.status, ReconciliationStatus)
    return setup.retained_result().summary.acceptance


def by_criterion(evaluation):
    return {item.criterion: item for item in evaluation.criteria}


@pytest.mark.parametrize(
    "threshold,verdict",
    [
        ("66.67", Verdict.FAIL),
        ("66.66", Verdict.PASS),
        ("0", Verdict.PASS),
        ("1e-900000", Verdict.PASS),
    ],
)
def test_exact_threshold_comparison_independent_of_display_rounding(threshold, verdict):
    setup = csv_pair(b"v\na\nb\nc\n", b"v\na\nb\nd\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    policy = AcceptanceConfig(AcceptanceMode.CONFIGURABLE, minimum_overall=Decimal(threshold))
    evaluation = evaluate(setup, policy)
    assert evaluation.verdict is verdict
    criteria = by_criterion(evaluation)
    assert f"{float(criteria[Criterion.OVERALL].actual.value):.2f}" == "66.67"
    assert criteria[Criterion.MISMATCH_PAIRS].outcome is CriterionOutcome.NOT_CONFIGURED


def test_explicit_zero_and_dormancy_survive_mode_switch():
    setup = csv_pair(b"k,v\na,x\n", b"k,v\na,y\n")
    configure_mode(setup, ComparisonMode.KEY_BASED)
    policy = AcceptanceConfig(AcceptanceMode.CONFIGURABLE, maximum_mismatches=0)
    assert evaluate(setup, policy).verdict is Verdict.FAIL
    setup.set_mode(ComparisonMode.KEYLESS)
    state = execute(setup)
    evaluation = setup.retained_result().summary.acceptance
    criterion = by_criterion(evaluation)[Criterion.MISMATCH_PAIRS]
    assert state.status is ReconciliationStatus.SUCCESS
    assert criterion.expected == 0 and criterion.outcome is CriterionOutcome.NOT_APPLICABLE
    assert criterion.actual.state is MetricState.NOT_APPLICABLE
    assert evaluation.verdict is Verdict.NOT_EVALUATED
    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert execute(setup).status is ReconciliationStatus.SUCCESS
    assert setup.retained_result().summary.acceptance.verdict is Verdict.FAIL


@pytest.mark.parametrize("mode", list(ComparisonMode))
def test_empty_inputs_confirm_undefined_in_all_acceptance_modes(mode):
    setup = csv_pair(b"k,v\n", b"k,v\n")
    configure_mode(setup, mode)
    assert execute(setup).status is ReconciliationStatus.SUCCESS_WITH_WARNINGS
    assert setup.retained_result().summary.acceptance.verdict is Verdict.NOT_EVALUATED
    assert evaluate(setup, AcceptanceConfig(AcceptanceMode.STRICT)).verdict is Verdict.FAIL
    policy = AcceptanceConfig(
        AcceptanceMode.CONFIGURABLE,
        minimum_overall=Decimal(0),
        maximum_source_only=0,
        maximum_target_only=0,
    )
    evaluation = evaluate(setup, policy)
    criteria = by_criterion(evaluation)
    assert evaluation.verdict is Verdict.FAIL
    assert criteria[Criterion.OVERALL].actual.state is MetricState.UNDEFINED
    assert criteria[Criterion.OVERALL].actual.value is None
    assert criteria[Criterion.SOURCE_ONLY].outcome is CriterionOutcome.PASS
    assert criteria[Criterion.TARGET_ONLY].outcome is CriterionOutcome.PASS


def test_quality_guard_precedence_and_all_failure_details():
    setup = csv_pair(b"k,v\na,x\nb,b\n,invalid\n", b"k,v\na,y\nc,c\n")
    configure_mode(setup, ComparisonMode.KEY_BASED)
    policy = AcceptanceConfig(AcceptanceMode.CONFIGURABLE)
    evaluation = evaluate(setup, policy)
    assert evaluation.verdict is Verdict.FAIL
    assert by_criterion(evaluation)[Criterion.QUALITY_GUARD].actual.value == 1
    assert (
        evaluate(setup, replace(policy, allow_quality_exclusions=True)).verdict
        is Verdict.NOT_EVALUATED
    )
    full = replace(
        policy,
        minimum_overall=Decimal(100),
        maximum_mismatches=0,
        maximum_source_only=0,
        maximum_target_only=0,
    )
    evaluation = evaluate(setup, full)
    assert evaluation.verdict is Verdict.FAIL
    assert all(item.outcome is CriterionOutcome.FAIL for item in evaluation.criteria)
    assert evaluation.reason == by_criterion(evaluation)[Criterion.QUALITY_GUARD].reason


@pytest.mark.parametrize("mode", list(ComparisonMode))
def test_strict_pass_with_rule_matches_and_intentional_deduplication(mode):
    setup = csv_pair(b"k,v\na,APPLE\na,APPLE\n", b"k,v\na,apple\n")
    configure_mode(setup, mode)
    setup.set_deduplication(Side.SOURCE, DeduplicationConfig(enabled=True))
    apply_normalization(setup, NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    assert evaluate(setup, AcceptanceConfig(AcceptanceMode.STRICT)).verdict is Verdict.PASS
    result = setup.retained_result()
    assert result.counts.rule_matches == result.counts.source.deduplicated == 1


@pytest.mark.parametrize(
    "policy,criterion",
    [
        (ResidualDuplicatePolicy.EXCLUDE, Criterion.DUPLICATE_EXCLUSIONS),
        (ResidualDuplicatePolicy.IDENTICAL_FIRST, Criterion.UNRESOLVED_DUPLICATES),
    ],
)
def test_strict_rejects_residual_quality_despite_full_eligible_agreement(policy, criterion):
    setup = csv_pair(b"k,v\na,1\na,2\nb,5\n", b"k,v\na,3\na,4\nb,5\n")
    configure_mode(setup, ComparisonMode.KEY_BASED)
    setup.set_residual_duplicate_policy(policy)
    evaluation = evaluate(setup, AcceptanceConfig(AcceptanceMode.STRICT))
    assert evaluation.verdict is Verdict.FAIL
    criteria = by_criterion(evaluation)
    assert criteria[criterion].outcome is CriterionOutcome.FAIL
    assert criteria[Criterion.OVERALL].outcome is CriterionOutcome.PASS
    assert criteria[Criterion.MISMATCH_PAIRS].actual.value == 0


def test_strict_rejects_unresolved_requested_deduplication_without_removals():
    rows = b"k,slot,rank,v\na,1,bad,x\nb,1,9,y\n"
    setup = csv_pair(rows, rows)
    key, slot, rank, _ = setup.mapping().suggestions
    for pair in (key, slot, rank):
        setup.save_mapping(pair, replacing=pair, compare=False)
    setup.set_keys((key,), invalid_policy=setup.settings.key.invalid_policy)
    apply_normalization(
        setup,
        NormalizationSettings().with_column(
            Side.SOURCE, rank.source, ColumnRules(conversion=NumericRules(target="Integer"))
        ),
    )
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    setup.set_deduplication(
        Side.SOURCE,
        DeduplicationConfig(
            enabled=True,
            basis=DuplicateBasis.KEY,
            key=(slot.source,),
            retention=Retention.ORDERED,
            order=(OrderColumn(rank.source),),
        ),
    )
    evaluation = evaluate(setup, AcceptanceConfig(AcceptanceMode.STRICT))
    assert evaluation.verdict is Verdict.FAIL
    criteria = by_criterion(evaluation)
    assert criteria[Criterion.UNRESOLVED_DEDUPLICATION].actual.value == 1
    assert criteria[Criterion.UNRESOLVED_DUPLICATES].actual.value == 0
    assert criteria[Criterion.OVERALL].actual.value == 100


def test_strict_rejects_active_excel_error_but_passes_excluded_only():
    owner = "r12-strict-excel"
    selection, _, resources = make_session(owner=owner)
    ingestion = DatasetIngestion(owner, selection, resources, parse_delimited, parse_excel)
    setup = ComparisonSetup(owner, selection, ingestion)
    _ingest(selection, ingestion, Side.SOURCE, b"amount,day\ntext,Monday\n")
    book = Workbook()
    book.active.append(("amount", "day"))
    book.active.append(("#N/A", "Monday"))
    data = BytesIO()
    book.save(data)
    selection.submit(Side.TARGET, SourceFormat.EXCEL, "target.xlsx", data.getvalue())
    ingestion.set_draft(Side.TARGET, ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))
    assert ingestion.ingest(Side.TARGET).diagnostic is None
    setup.schema.refresh()
    amount, day = setup.mapping().suggestions
    for pair in (amount, day):
        setup.save_mapping(pair)
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    policy = AcceptanceConfig(AcceptanceMode.STRICT)
    active = evaluate(setup, policy)
    assert active.verdict is Verdict.FAIL
    assert by_criterion(active)[Criterion.ACTIVE_ERRORS].actual.value == 1
    setup.save_mapping(amount, replacing=amount, compare=False)
    excluded = evaluate(setup, policy)
    assert excluded.verdict is Verdict.PASS
    assert by_criterion(excluded)[Criterion.ACTIVE_ERRORS].actual.value == 0
    assert setup.retained_result().summary.target_quality.excel_error_cells == 1


def test_acceptance_draft_admission_and_atomic_failure_preserve_snapshot(monkeypatch):
    setup = csv_pair(b"v\na\n", b"v\na\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert execute(setup).status is ReconciliationStatus.SUCCESS
    previous = setup.retained_result()
    strict = AcceptanceConfig(AcceptanceMode.STRICT)
    setup.stage_acceptance(strict)
    assert setup.review_execution().status is CheckStatus.BLOCKED
    assert setup.retained_result() == previous
    assert execute(setup).status is ExecutionFailure.VALIDATION_FAILED
    setup.discard_acceptance()
    assert setup.acceptance_draft == previous.settings.acceptance
    apply(setup, strict)
    stale = setup.retained_result()
    assert not stale.current and stale.summary == previous.summary

    def failed(*_):
        raise MemoryError

    with monkeypatch.context() as patch:
        patch.setattr(reconciliation, "evaluate_acceptance", failed)
        assert execute(setup).status is ExecutionFailure.FAILED
        assert setup.retained_result() == stale
        assert not setup.execution_active
    assert execute(setup).status is ReconciliationStatus.SUCCESS
    replacement = setup.retained_result()
    assert replacement.current and replacement.execution_id != previous.execution_id
    assert replacement.summary.acceptance.verdict is Verdict.PASS
    assert replacement.settings.acceptance == strict


@pytest.mark.parametrize(
    "field,value",
    [
        ("minimum_overall", Decimal("NaN")),
        ("minimum_overall", Decimal("101")),
        ("maximum_source_only", -1),
        ("maximum_target_only", True),
        ("allow_quality_exclusions", "No"),
    ],
)
def test_invalid_active_configuration_is_rejected(field, value):
    setup = csv_pair(b"v\nx\n", b"v\nx\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.stage_acceptance(replace(AcceptanceConfig(AcceptanceMode.CONFIGURABLE), **{field: value}))
    with pytest.raises(ValueError):
        setup.apply_acceptance()
    assert execute(setup).status is ExecutionFailure.VALIDATION_FAILED
    assert setup.retained_result() is None


def test_dormant_invalid_limit_requires_correction_when_reactivated():
    setup = csv_pair(b"v\nx\n", b"v\nx\n")
    setup.set_mode(ComparisonMode.KEYLESS)
    policy = AcceptanceConfig(AcceptanceMode.CONFIGURABLE, maximum_mismatches=-1)
    assert evaluate(setup, policy).verdict is Verdict.NOT_EVALUATED
    setup.set_mode(ComparisonMode.ROW_POSITION)
    assert setup.settings.acceptance.maximum_mismatches == -1
    assert execute(setup).status is ExecutionFailure.VALIDATION_FAILED


def test_strict_reports_retained_conversion_pair_as_active_error():
    setup = csv_pair(b"v\nwrong\n", b"v\n1\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    decimal_columns(setup, setup.mapping().suggestions)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    evaluation = evaluate(setup, AcceptanceConfig(AcceptanceMode.STRICT))
    criteria = by_criterion(evaluation)
    assert criteria[Criterion.ACTIVE_ERRORS].actual.value == 1
    assert criteria[Criterion.MISMATCH_PAIRS].actual.value == 0
    assert evaluation.verdict is Verdict.FAIL


def test_structural_schema_warning_fails_strict_until_explicitly_resolved():
    setup = csv_pair(b"v,extra\nx,z\n", b"v\nx\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    policy = AcceptanceConfig(AcceptanceMode.STRICT)
    unresolved = evaluate(setup, policy)
    assert unresolved.verdict is Verdict.FAIL
    assert by_criterion(unresolved)[Criterion.SCHEMA_ISSUES].actual.value == 1
    assert by_criterion(unresolved)[Criterion.OVERALL].actual.value == 100
    side, column = setup.mapping().unresolved[0]
    setup.exclude_column(side, column)
    resolved = evaluate(setup, policy)
    assert resolved.verdict is Verdict.PASS
    assert setup.retained_result().status is ReconciliationStatus.SUCCESS


def test_configurable_explicit_count_boundaries_and_independent_guard():
    setup = csv_pair(b"k,v\na,x\nb,left\n,invalid\n", b"k,v\na,y\nc,right\n")
    configure_mode(setup, ComparisonMode.KEY_BASED)
    policy = AcceptanceConfig(
        AcceptanceMode.CONFIGURABLE,
        maximum_mismatches=1,
        maximum_source_only=1,
        maximum_target_only=1,
        allow_quality_exclusions=True,
    )
    passed = evaluate(setup, policy)
    assert passed.verdict is Verdict.PASS
    assert by_criterion(passed)[Criterion.QUALITY_GUARD].actual.value == 1
    for limit in ("maximum_mismatches", "maximum_source_only", "maximum_target_only"):
        assert evaluate(setup, replace(policy, **{limit: 0})).verdict is Verdict.FAIL


def test_strict_names_distinct_unmatched_and_invalid_key_counts():
    setup = csv_pair(b"k,v\na,x\nb,left\n,invalid\n", b"k,v\na,x\nc,right\n")
    configure_mode(setup, ComparisonMode.KEY_BASED)
    evaluation = evaluate(setup, AcceptanceConfig(AcceptanceMode.STRICT))
    assert evaluation.verdict is Verdict.FAIL
    criteria = by_criterion(evaluation)
    for criterion in (Criterion.SOURCE_ONLY, Criterion.TARGET_ONLY, Criterion.INVALID_KEYS):
        assert criteria[criterion].actual.value == 1
        assert criteria[criterion].outcome is CriterionOutcome.FAIL


def test_resolved_inferred_type_difference_can_pass_strict_without_schema_warning():
    setup = csv_pair(b"v\n 1 \n", b"v\n1\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    (mapping,) = setup.mapping().suggestions
    normalization = (
        NormalizationSettings(defaults=GlobalRules(trim=True))
        .with_column(
            Side.SOURCE,
            mapping.source,
            ColumnRules(conversion=NumericRules(target="Decimal")),
        )
        .with_column(
            Side.TARGET, mapping.target, ColumnRules(conversion=NumericRules(target="Decimal"))
        )
    )
    apply_normalization(setup, normalization)
    evaluation = evaluate(setup, AcceptanceConfig(AcceptanceMode.STRICT))
    result = setup.retained_result()
    assert result.summary.schema.resolved_types == (mapping,)
    assert result.summary.schema.unresolved_count == 0
    assert evaluation.verdict is Verdict.PASS
    assert result.status is ReconciliationStatus.SUCCESS
