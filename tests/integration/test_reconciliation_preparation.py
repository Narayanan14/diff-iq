"""R11-AC-002–004/009: actual ingestion, preparation gates, and record accounting."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
from threading import Event

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from openpyxl import Workbook
from test_comparison_probe import pinned_inputs
from test_comparison_setup import _ingest, _session
from test_dataset_ingestion import make_session

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_rules import ComparisonRules, Rounding, RuleSettings
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    OrderColumn,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
    Retention,
)
from diffiq.domain.execution import ExecutionFailure, ExecutionStage, Severity
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.normalization import (
    Action,
    Case,
    ColumnRules,
    GlobalRules,
    NormalizationSettings,
    NullRules,
    NumericRules,
    Override,
    TemporalRules,
)
from diffiq.domain.normalization_prepare import CellState, NormalizationLimit
from diffiq.domain.reconciliation_preparation import PreparationDisposition
from diffiq.domain.schema import SchemaPolicy
from diffiq.domain.sources import Side, SourceFormat
from diffiq.ingestion.delimited_parser import parse_delimited
from diffiq.ingestion.excel_parser import parse_excel
from diffiq.services import comparison_setup
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.dataset_ingestion import DatasetIngestion
from diffiq.services.ingestion_contracts import ExcelErrorPolicy, ExcelSettings


def csv_pair(source, target):
    selection, ingestion, setup = _session()
    for side, content in ((Side.SOURCE, source), (Side.TARGET, target)):
        _ingest(selection, ingestion, side, content)
    setup.schema.refresh()
    for pair in setup.mapping().suggestions:
        setup.save_mapping(pair)
    return setup


def run(setup):
    admission = setup.admit_execution()
    assert admission.plan is not None, admission.diagnostics
    return setup.prepare_execution(admission.plan)


def apply_normalization(setup, normalization):
    setup.stage_normalization(normalization)
    setup.apply_normalization()


def codes(result, severity=Severity.WARNING):
    return {item.code for item in result.diagnostics if item.severity is severity}


@pytest.mark.parametrize("explicit_conversion", [False, True])
def test_decision_62_blocks_preserved_ordinary_excel_errors(explicit_conversion):
    _, _, setup, amount, _ = pinned_inputs()
    setup.set_mode(ComparisonMode.ROW_POSITION)
    normalization = setup.settings.normalization
    if explicit_conversion:
        normalization = normalization.with_column(
            Side.TARGET, amount.target, ColumnRules(conversion=NumericRules(target="Decimal"))
        )
    else:
        normalization = normalization.with_column(Side.SOURCE, amount.source, ColumnRules())
    apply_normalization(setup, normalization)

    strict = run(setup)
    assert strict.failure is ExecutionFailure.VALIDATION_FAILED
    assert strict.stage is ExecutionStage.CONVERSION and not strict.populations
    assert "EXCEL_CELL_ERROR" in codes(strict, Severity.BLOCKING)
    error = strict.prepared[1].diagnostic_page(amount.target.internal_id, 0, 1).row(0, named=True)
    assert error["original"]["lexical"] == "#N/A"
    assert error["worksheet_row"] == 5 and error["reason"] == CellState.EXCEL_ERROR
    assert error["expected_type"] == ("Decimal" if explicit_conversion else None)

    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    cont = run(setup)
    assert cont.failure is None
    assert "EXCEL_CELL_ERROR" in codes(cont)
    assert (
        cont.populations[1].records["disposition"].to_list()
        == [
            PreparationDisposition.PENDING_MATCH,
        ]
        * 4
    )
    setup.save_mapping(amount, replacing=amount, compare=False)
    setup.set_preparation_error_policy(PreparationErrorPolicy.STRICT)
    excluded = run(setup)
    assert excluded.failure is None
    assert "EXCEL_CELL_ERROR" not in codes(excluded)


def test_excel_key_error_uses_invalid_key_policy_and_native_date_matches_semantic_token():
    owner = "excel-keys"
    selection, _, resources = make_session(owner=owner)
    ingestion = DatasetIngestion(owner, selection, resources, parse_delimited, parse_excel)
    setup = ComparisonSetup(owner, selection, ingestion)
    _ingest(selection, ingestion, Side.SOURCE, b"Key,Value\n2026-04-01,a\n,b\n")
    book = Workbook()
    book.active.append(("Key", "Value"))
    book.active.append((date(2026, 4, 1), "a"))
    book.active.append(("#N/A", "b"))
    book.active.append(("literal", "c"))
    # Keep the ordinary Excel error spelling as comparison text on one original.
    book.active["B4"] = "#N/A"
    book.active["B4"].data_type = "s"
    book.active["A4"] = date(2026, 4, 2)
    data = BytesIO()
    book.save(data)
    selection.submit(Side.TARGET, SourceFormat.EXCEL, "target.xlsx", data.getvalue())
    ingestion.set_draft(Side.TARGET, ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))
    assert ingestion.ingest(Side.TARGET).diagnostic is None
    setup.schema.refresh()
    key, value = setup.mapping().suggestions
    setup.save_mapping(key, compare=False)
    setup.save_mapping(value)
    apply_normalization(
        setup,
        NormalizationSettings().with_column(
            Side.SOURCE, key.source, ColumnRules(conversion=TemporalRules(target="Date"))
        ),
    )
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    result = run(setup)
    assert result.failure is None
    left, right = result.populations
    assert left.records["disposition"].to_list() == ["PENDING_MATCH", "INVALID_KEY"]
    assert right.records["disposition"].to_list() == [
        "PENDING_MATCH",
        "INVALID_KEY",
        "PENDING_MATCH",
    ]
    assert left.keys["key_0"][0] == right.keys["key_0"][0] == "date:739707"
    right_original = right.audit.dataset
    assert right_original.lineage["worksheet_row"].to_list() == [2, 3, 4]
    assert (
        result.prepared[1].column(value.target.internal_id).cells["state"][2] == CellState.ORIGINAL
    )
    assert "INVALID_KEY" in codes(result)

    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.STRICT)
    invalid = run(setup)
    assert invalid.failure is ExecutionFailure.VALIDATION_FAILED
    assert invalid.stage is ExecutionStage.MATCHING_INPUTS
    assert "INVALID_KEY" in codes(invalid, Severity.BLOCKING)

    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_deduplication(
        Side.TARGET, DeduplicationConfig(True, DuplicateBasis.KEY, (key.target,))
    )
    strict_dedup = run(setup)
    assert strict_dedup.failure is ExecutionFailure.VALIDATION_FAILED
    assert strict_dedup.stage is ExecutionStage.DEDUPLICATION
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    retained = run(setup)
    assert retained.failure is None
    assert retained.audits[1].retained_ids().to_list() == [2, 3, 4]
    assert "DEDUPLICATION_ISSUES" in codes(retained)


@pytest.mark.parametrize("mode", list(ComparisonMode))
def test_incompatible_actual_temporal_domains_block_at_preparation(mode):
    setup = csv_pair(
        b"Stamp,Value\n2026-04-01T12:00:00,a\n",
        b"Stamp,Value\n2026-04-01T12:00:00Z,a\n",
    )
    stamp, _ = setup.mapping().suggestions
    setup.set_mode(mode)
    if mode is ComparisonMode.KEY_BASED:
        setup.save_mapping(stamp, replacing=stamp, compare=False)
        setup.set_keys((stamp,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    rules = ColumnRules(conversion=TemporalRules(target="Datetime"))
    normalization = (
        NormalizationSettings()
        .with_column(Side.SOURCE, stamp.source, rules)
        .with_column(Side.TARGET, stamp.target, rules)
    )
    apply_normalization(setup, normalization)
    result = run(setup)
    assert result.failure is ExecutionFailure.VALIDATION_FAILED
    assert result.stage is ExecutionStage.MATCHING_INPUTS
    assert codes(result, Severity.BLOCKING) & {
        "INCOMPATIBLE_PREPARED_DOMAIN",
        "INCOMPATIBLE_KEY_DOMAIN",
    }

    by_date = ColumnRules(conversion=TemporalRules(target="Date"))
    apply_normalization(
        setup,
        normalization.with_column(Side.SOURCE, stamp.source, by_date).with_column(
            Side.TARGET, stamp.target, by_date
        ),
    )
    assert run(setup).failure is None


def test_required_strict_conversion_fails_before_deduplication_even_if_record_could_be_removed():
    setup = csv_pair(b"K,V\na,1\na,broken\n", b"K,V\na,1\n")
    key, value = setup.mapping().suggestions
    setup.set_schema(policy=SchemaPolicy.STRICT)
    setup.schema.refresh()
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_deduplication(
        Side.SOURCE, DeduplicationConfig(True, DuplicateBasis.KEY, (key.source,))
    )
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    rule = ColumnRules(conversion=NumericRules(target="Integer"))
    apply_normalization(
        setup,
        NormalizationSettings()
        .with_column(Side.SOURCE, value.source, rule)
        .with_column(Side.TARGET, value.target, rule),
    )
    failed = run(setup)
    assert failed.failure is ExecutionFailure.VALIDATION_FAILED
    assert failed.stage is ExecutionStage.CONVERSION and not failed.audits
    assert "STRICT_SCHEMA_CONVERSION_FAILED" in codes(failed, Severity.BLOCKING)


def test_ordered_dedup_and_composite_collision_survivors_remain_in_original_order():
    setup = csv_pair(
        b"K,Region,Stamp,Rank\n A ,n,2026-01-02T03:00:00,8\nb,n,2026-01-01T02:00:00,1\n"
        b"a,n,2026-01-02T03:00:00,9\na,s,2026-01-02T03:00:00,1\n",
        b"K,Region,Stamp,Rank\na,n,2026-01-02T03:00:00,9\n",
    )
    key, region, stamp, rank = setup.mapping().suggestions
    setup.set_keys((key, region), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    case_rule = ColumnRules(case=Override[Case](action=Action.OVERRIDE, value=Case.LOWER))
    normalization = (
        NormalizationSettings(defaults=GlobalRules(trim=True))
        .with_column(Side.SOURCE, key.source, case_rule)
        .with_column(Side.TARGET, key.target, case_rule)
    )
    normalization = normalization.with_column(
        Side.SOURCE, stamp.source, ColumnRules(conversion=TemporalRules(target="Datetime"))
    ).with_column(Side.SOURCE, rank.source, ColumnRules(conversion=NumericRules(target="Integer")))
    apply_normalization(setup, normalization)
    setup.set_deduplication(
        Side.SOURCE,
        DeduplicationConfig(
            True,
            DuplicateBasis.KEY,
            (key.source, region.source),
            Retention.ORDERED,
            (OrderColumn(stamp.source, descending=True), OrderColumn(rank.source, descending=True)),
        ),
    )
    result = run(setup)
    assert result.failure is None
    source, target = result.populations
    assert "POSITIONAL_ALIGNMENT" not in codes(result)
    assert source.normalization_collisions == 1
    assert source.audit.retained_ids().to_list() == [3, 4, 5]
    assert source.records["disposition"].to_list() == ["DEDUPLICATED"] + ["PENDING_MATCH"] * 3
    assert source.keys["record_id"].to_list() == [3, 4, 5]
    assert target.records["disposition"].to_list() == ["PENDING_MATCH"]
    assert source.audit.page(0, 4)["retained_record_id"][0] == 4
    assert source.audit.dataset.values.to_series().to_list() == [" A ", "b", "a", "a"]


def test_order_failure_keeps_group_and_positional_alignment_when_supported():
    setup = csv_pair(b"K,Rank\na,9\na,broken\nb,10\nb,2\n", b"K,Rank\na,6\nb,5\n")
    key, rank = setup.mapping().suggestions
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    setup.set_deduplication(
        Side.SOURCE,
        DeduplicationConfig(
            True,
            DuplicateBasis.KEY,
            (key.source,),
            Retention.ORDERED,
            (OrderColumn(rank.source),),
        ),
    )
    apply_normalization(
        setup,
        NormalizationSettings().with_column(
            Side.SOURCE, rank.source, ColumnRules(conversion=NumericRules(target="Integer"))
        ),
    )
    result = run(setup)
    assert result.failure is None
    source, target = result.populations
    assert source.audit.unresolved_groups == 1
    assert source.audit.retained_ids().to_list() == [2, 3, 5]
    assert source.records["disposition"].to_list() == [
        "PENDING_MATCH",
        "PENDING_MATCH",
        "DEDUPLICATED",
        "PENDING_MATCH",
    ]
    assert target.audit.removed == 0
    assert {"POSITIONAL_ALIGNMENT", "DEDUPLICATION_ISSUES", "CONVERSION_ERROR"} <= codes(result)


@pytest.mark.parametrize("mode", list(ComparisonMode))
def test_header_only_inputs_produce_empty_populations_and_warning(mode):
    setup = csv_pair(b"K,V\n", b"K,V\n")
    key, _ = setup.mapping().suggestions
    setup.set_mode(mode)
    if mode is ComparisonMode.KEY_BASED:
        setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    result = run(setup)
    assert result.failure is None
    assert all(item.records.is_empty() for item in result.populations)
    assert codes(result) == {"EMPTY_INPUT"}


def test_keyless_failures_excluded_and_both_null_states_remain_pending():
    setup = csv_pair(b"K,V\n1,\n2,N/A\n3,broken\n", b"K,V\n1,10\n")
    _, value = setup.mapping().suggestions
    setup.set_mode(ComparisonMode.KEYLESS)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    rule = ColumnRules(
        conversion=NumericRules(target="Integer"),
        nulls=Override[NullRules](
            action=Action.OVERRIDE,
            value=NullRules(literals=("N/A",)),
        ),
    )
    apply_normalization(setup, NormalizationSettings().with_column(Side.SOURCE, value.source, rule))
    result = run(setup)
    assert result.failure is None
    assert result.populations[0].records["disposition"].to_list() == [
        "PENDING_MATCH",
        "PENDING_MATCH",
        "SIGNATURE_CONVERSION_ERROR",
    ]
    assert result.prepared[0].column(value.source.internal_id).cells["state"].to_list() == [
        CellState.ORIGINAL_NULL,
        CellState.NORMALIZED_NULL,
        CellState.FAILED,
    ]


def test_composite_failed_key_distinct_from_null_and_cross_side_exclusion():
    setup = csv_pair(b"K,R,V\n1,a,x\n01,a,x\nbad,a,y\n,a,z\n2,b,w\n", b"K,R,V\n1,a,x\n2,b,w\n")
    key, region, _ = setup.mapping().suggestions
    setup.set_keys((key, region), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    rule = ColumnRules(conversion=NumericRules(target="Integer"))
    apply_normalization(
        setup,
        NormalizationSettings()
        .with_column(Side.SOURCE, key.source, rule)
        .with_column(Side.TARGET, key.target, rule),
    )
    result = run(setup)
    assert result.failure is None
    source, target = result.populations
    assert source.records["disposition"].to_list() == [
        "DUPLICATE_EXCLUDED",
        "DUPLICATE_EXCLUDED",
        "KEY_CONVERSION_ERROR",
        "INVALID_KEY",
        "PENDING_MATCH",
    ]
    assert target.records["disposition"].to_list() == ["DUPLICATE_EXCLUDED", "PENDING_MATCH"]
    assert source.keys["key_0"].to_list() == ["number:2"]
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.STRICT)
    assert "DUPLICATE_KEY" in codes(run(setup), Severity.BLOCKING)
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.IDENTICAL_FIRST)
    assert run(setup).populations[0].keys["record_id"].to_list() == [2, 3, 6]


@settings(max_examples=16, deadline=None)
@given(st.lists(st.sampled_from(["A", "a", "B", "b", "C"]), min_size=1, max_size=15))
def test_preparation_conserves_originals_and_first_survivors(keys):
    data = ("K,V\n" + "".join(f"{key},{index}\n" for index, key in enumerate(keys))).encode()
    setup = csv_pair(data, b"K,V\n")
    key, _ = setup.mapping().suggestions
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_deduplication(
        Side.SOURCE, DeduplicationConfig(True, DuplicateBasis.KEY, (key.source,))
    )
    apply_normalization(setup, NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    first = run(setup)
    again = run(setup)
    assert first.failure is None and again.failure is None
    records = first.populations[0].records
    assert records.equals(again.populations[0].records)
    expected_first = {}
    for index, key in enumerate(keys):
        expected_first.setdefault(key.lower(), index)
    ids = set(expected_first.values())
    assert records["original_position"].to_list() == list(range(len(keys)))
    assert records["removed"].to_list() == [index not in ids for index in range(len(keys))]
    assert records["record_id"].n_unique() == len(keys)
    assert (records["disposition"] == "PENDING_MATCH").sum() == len(ids)


def test_prepare_cannot_publish_after_settings_change_or_run_twice(monkeypatch):
    setup = csv_pair(b"K,V\na,x\n", b"K,V\na,x\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    plan = setup.admit_execution().plan
    assert plan is not None
    entered, release = Event(), Event()
    prepare = comparison_setup.prepare_reconciliation

    def paused(plan):
        entered.set()
        assert release.wait(10)
        return prepare(plan)

    monkeypatch.setattr(comparison_setup, "prepare_reconciliation", paused)
    with ThreadPoolExecutor() as pool:
        future = pool.submit(setup.prepare_execution, plan)
        try:
            assert entered.wait(10)
            assert setup.admit_execution().plan is None
            assert setup.prepare_execution(plan).failure is ExecutionFailure.FAILED
            setup.set_mode(ComparisonMode.KEYLESS)
            setup.set_mode(ComparisonMode.ROW_POSITION)
        finally:
            release.set()
        result = future.result(10)
    assert result.failure is ExecutionFailure.FAILED
    assert "STALE_EXECUTION" in codes(result, Severity.BLOCKING)
    assert not result.populations
    assert run(setup).failure is None


def test_preparation_limit_fails_explicitly_and_releases_slot(monkeypatch):
    setup = csv_pair(b"K,V\na,x\n", b"K,V\na,x\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)

    def exhausted(plan):
        raise NormalizationLimit("Private operand must not appear in errors.")

    with monkeypatch.context() as patch:
        patch.setattr(comparison_setup, "prepare_reconciliation", exhausted)
        result = run(setup)
    assert result.failure is ExecutionFailure.FAILED
    assert "PREPARATION_LIMIT" in codes(result, Severity.BLOCKING)
    assert "Private operand" not in result.diagnostics[0].message
    assert not result.populations and run(setup).failure is None


def test_exact_dedup_uses_originals_and_keeps_post_dedup_duplicate_group_evidence():
    setup = csv_pair(b"K,V\nA,x\na,x\nA,x\n", b"K,V\na,x\n")
    key, _ = setup.mapping().suggestions
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    apply_normalization(setup, NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    setup.set_deduplication(Side.SOURCE, DeduplicationConfig(enabled=True))
    result = run(setup)
    assert result.failure is None
    source, target = result.populations
    assert source.audit.retained_ids().to_list() == [2, 3]
    assert source.normalization_collisions == 1
    assert source.records["disposition"].to_list() == [
        "DUPLICATE_EXCLUDED",
        "DUPLICATE_EXCLUDED",
        "DEDUPLICATED",
    ]
    assert source.keys.is_empty() and target.keys.is_empty()
    assert source.excluded_keys.rows() == [(2, "text:a"), (3, "text:a")]
    assert target.excluded_keys.rows() == [(2, "text:a")]


def test_actual_nonnumeric_operand_blocks_rounding_for_mixed_native_column():
    owner = "mixed-domains"
    selection, _, resources = make_session(owner=owner)
    ingestion = DatasetIngestion(owner, selection, resources, parse_delimited, parse_excel)
    setup = ComparisonSetup(owner, selection, ingestion)
    for side, values in ((Side.SOURCE, (1, "x")), (Side.TARGET, (1, 2))):
        book = Workbook()
        book.active.append(("Amount",))
        for value in values:
            book.active.append((value,))
        stream = BytesIO()
        book.save(stream)
        selection.submit(side, SourceFormat.EXCEL, "fixture.xlsx", stream.getvalue())
        assert ingestion.ingest(side).diagnostic is None
    setup.set_mode(ComparisonMode.KEYLESS)
    setup.schema.refresh()
    (amount,) = setup.mapping().suggestions
    setup.save_mapping(amount)
    setup.stage_rules(RuleSettings(ComparisonRules(rounding=Rounding(scale=2))))
    setup.apply_rules()

    failed = run(setup)
    assert failed.failure is ExecutionFailure.VALIDATION_FAILED
    assert failed.stage is ExecutionStage.MATCHING_INPUTS
    assert "INCOMPATIBLE_PREPARED_DOMAIN" in codes(failed, Severity.BLOCKING)
