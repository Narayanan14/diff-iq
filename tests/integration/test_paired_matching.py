"""R11-AC-005/006/008/009 independent paired outcome and lineage fixtures."""

from datetime import date
from fractions import Fraction
from io import BytesIO

from openpyxl import Workbook
from test_comparison_setup import _ingest
from test_dataset_ingestion import make_session
from test_reconciliation_preparation import apply_normalization, csv_pair

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.comparison_rules import ComparisonRules, Rounding, RuleSettings
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
)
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
from diffiq.domain.paired_matching import CELL_OUTCOMES, reconcile_paired
from diffiq.domain.sources import Side, SourceFormat
from diffiq.ingestion.delimited_parser import parse_delimited
from diffiq.ingestion.excel_parser import parse_excel
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.dataset_ingestion import DatasetIngestion
from diffiq.services.ingestion_contracts import ExcelErrorPolicy, ExcelSettings


def prepared_pair(setup):
    admitted = setup.admit_execution()
    assert admitted.plan is not None, admitted.diagnostics
    plan = admitted.plan
    prepared = setup.prepare_execution(plan)
    assert prepared.failure is None, prepared.diagnostics
    return plan, prepared


def match(setup):
    plan, prepared = prepared_pair(setup)
    evidence, records = reconcile_paired(plan, prepared)
    return plan, prepared, evidence, records


def decimal_columns(setup, pairs, normalization=NormalizationSettings()):
    for pair in pairs:
        for side, column in ((Side.SOURCE, pair.source), (Side.TARGET, pair.target)):
            normalization = normalization.with_column(
                side, column, ColumnRules(conversion=NumericRules(target="Decimal"))
            )
    apply_normalization(setup, normalization)


def rule_settings(setup, rules):
    setup.stage_rules(RuleSettings(rules))
    setup.apply_rules()


def test_identical_first_then_unique_residual_then_unresolved_and_side_only():
    setup = csv_pair(
        b"id,amount\na,100\na,200\nb,1.001\nb,bad\nc,700\nc,800\nd,bad\n",
        b"id,amount\nb,1.002\na,200\nb,9\na,100.01\nc,700\ne,0\n",
    )
    key, amount = setup.mapping().suggestions
    setup.save_mapping(key, replacing=key, compare=False)
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.IDENTICAL_FIRST)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    decimal_columns(setup, (amount,))
    rule_settings(setup, ComparisonRules(absolute="0.05", rounding=Rounding(scale=2)))
    plan, prepared, evidence, (left, right) = match(setup)
    assert evidence.pairs.select(
        "source_position", "target_position", "basis", "outcome"
    ).rows() == [
        (0, 3, "UNAMBIGUOUS_RESIDUAL", "MATCH_WITH_RULES"),
        (1, 1, "IDENTICAL_FIRST", "EXACT_MATCH"),
        (4, 4, "IDENTICAL_FIRST", "EXACT_MATCH"),
    ]
    assert left["outcome"].to_list() == [
        "MATCH_WITH_RULES",
        "EXACT_MATCH",
        "DUPLICATE_UNRESOLVED",
        "DUPLICATE_UNRESOLVED",
        "EXACT_MATCH",
        "SOURCE_ONLY",
        "SOURCE_ONLY",
    ]
    assert right["outcome"].to_list() == [
        "DUPLICATE_UNRESOLVED",
        "EXACT_MATCH",
        "DUPLICATE_UNRESOLVED",
        "MATCH_WITH_RULES",
        "EXACT_MATCH",
        "TARGET_ONLY",
    ]
    assert left["eligible"].to_list() == [True, True, False, False, True, True, True]
    assert left["record_id"].to_list() == list(range(2, 9))
    assert CELL_OUTCOMES[evidence.cell_codes["column_0"][0]] is Outcome.TOLERANCE
    detail = evidence.explain_cell(plan, prepared, 0, 0)
    assert detail.difference == Fraction(1, 100)
    assert detail.source.record_id == 2 and detail.target.record_id == 5
    assert prepared.prepared[0].diagnostic_page(amount.source.internal_id, 0, 10)[
        "record_id"
    ].to_list() == [5, 8]


def test_positional_record_precedence_and_all_eight_cell_outcomes():
    setup = csv_pair(
        b"amount,other,nullable\n1,x,\n01,X,\n1.001,x,N/A\n100.004,x,\n9,x,\nBAD,x,\n6,x,\n",
        b"amount,other,nullable\n1,x,\n1,x,\n1.002,x,\n100.013,x,\n10,x,yes\n10,y,\n6,x,\n5,x,\n",
    )
    amount, other, nullable = setup.mapping().suggestions
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    normalization = NormalizationSettings(defaults=GlobalRules(case=Case.LOWER))
    normalization = normalization.with_column(
        Side.SOURCE,
        nullable.source,
        ColumnRules(
            nulls=Override[NullRules](action=Action.OVERRIDE, value=NullRules(literals=("N/A",)))
        ),
    )
    decimal_columns(setup, (amount,), normalization)
    rule_settings(setup, ComparisonRules(absolute="0.009", rounding=Rounding(scale=2)))
    plan, prepared, evidence, (left, right) = match(setup)
    expected = [
        "EXACT_MATCH",
        "MATCH_WITH_RULES",
        "MATCH_WITH_RULES",
        "MATCH_WITH_RULES",
        "MISMATCH",
        "CONVERSION_ERROR",
        "EXACT_MATCH",
    ]
    assert evidence.pairs["outcome"].to_list() == expected
    assert left["outcome"].to_list() == expected
    assert right["outcome"].to_list() == [*expected, "TARGET_ONLY"]
    assert left["eligible"].all() and right["eligible"].all()
    cells = evidence.cell_codes.drop("pair_id").rows()
    assert {CELL_OUTCOMES[code] for row in cells for code in row} == set(Outcome)
    assert evidence.explain_cell(plan, prepared, 3, 0).difference == Fraction(9, 1000)
    assert evidence.explain_cell(plan, prepared, 2, 2).normalized_null
    assert evidence.explain_cell(plan, prepared, 5, 1).outcome is Outcome.VALUE_MISMATCH
    assert evidence.pairs["target_position"].to_list() == list(range(7))


def test_composite_temporal_key_and_preserved_excel_error_pairs():
    owner = "paired-mixed"
    selection, _, resources = make_session(owner=owner)
    ingestion = DatasetIngestion(owner, selection, resources, parse_delimited, parse_excel)
    setup = ComparisonSetup(owner, selection, ingestion)
    _ingest(
        selection,
        ingestion,
        Side.SOURCE,
        b"day,region,value\n2026-01-02,east,x\n2026-01-02,west,ok\n",
    )
    workbook = Workbook()
    workbook.active.append(("day", "region", "value"))
    workbook.active.append((date(2026, 1, 2), "west", "ok"))
    workbook.active.append((date(2026, 1, 2), "east", "#N/A"))
    stream = BytesIO()
    workbook.save(stream)
    selection.submit(Side.TARGET, SourceFormat.EXCEL, "target.xlsx", stream.getvalue())
    ingestion.set_draft(Side.TARGET, ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))
    assert ingestion.ingest(Side.TARGET).diagnostic is None
    setup.schema.refresh()
    day, region, value = setup.mapping().suggestions
    for pair in (day, region, value):
        setup.save_mapping(pair, compare=pair == value)
    setup.set_keys((day, region), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    apply_normalization(
        setup,
        NormalizationSettings().with_column(
            Side.SOURCE, day.source, ColumnRules(conversion=TemporalRules(target="Date"))
        ),
    )
    plan, prepared, evidence, (left, right) = match(setup)
    assert evidence.pairs.select("source_position", "target_position").rows() == [(0, 1), (1, 0)]
    assert left["outcome"].to_list() == ["CONVERSION_ERROR", "EXACT_MATCH"]
    assert right["outcome"].to_list() == ["EXACT_MATCH", "CONVERSION_ERROR"]
    assert evidence.explain_cell(plan, prepared, 0, 0).target.reason == "EXCEL_CELL_ERROR"
    assert prepared.prepared[1].dataset.lineage["worksheet_row"].to_list() == [2, 3]


def test_nulls_respect_identical_first_setting_and_original_order():
    setup = csv_pair(b"k,v\na,\na,\na,x\n", b"k,v\na,\na,x\n")
    key, value = setup.mapping().suggestions
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.save_mapping(key, replacing=key, compare=False)
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.IDENTICAL_FIRST)
    _, _, evidence, (left, _) = match(setup)
    assert evidence.pairs.select("source_position", "target_position").rows() == [(0, 0), (2, 1)]
    assert left["outcome"].to_list() == ["EXACT_MATCH", "SOURCE_ONLY", "EXACT_MATCH"]
    rule_settings(setup, ComparisonRules(nulls_equal=False))
    _, _, evidence, (left, right) = match(setup)
    assert evidence.pairs.select("source_position", "target_position").rows() == [(2, 1)]
    assert left["outcome"].to_list() == [
        "DUPLICATE_UNRESOLVED",
        "DUPLICATE_UNRESOLVED",
        "EXACT_MATCH",
    ]
    assert right["outcome"].to_list() == ["DUPLICATE_UNRESOLVED", "EXACT_MATCH"]


def test_positional_dedup_preserves_surviving_order_and_original_lineage():
    setup = csv_pair(b"k,v\na,x\na,x\nb,y\nc,z\n", b"k,v\na,x\nb,y\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_deduplication(
        Side.SOURCE, DeduplicationConfig(enabled=True, basis=DuplicateBasis.EXACT)
    )
    _, prep, evidence, (left, _) = match(setup)
    assert evidence.pairs.select("source_position", "target_position").rows() == [(0, 0), (2, 1)]
    assert left["outcome"].to_list() == [
        "EXACT_MATCH",
        "DEDUPLICATED",
        "EXACT_MATCH",
        "SOURCE_ONLY",
    ]
    assert left["record_id"].to_list() == [2, 3, 4, 5]
    assert "POSITIONAL_ALIGNMENT" in {item.code for item in prep.diagnostics}
