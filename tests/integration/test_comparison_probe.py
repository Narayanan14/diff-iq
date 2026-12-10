"""Prescribed R10 evaluations with real ingestion, R09, and lifecycle fences."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
from threading import Event

import pytest
from openpyxl import Workbook
from test_comparison_setup import _ingest, _session
from test_dataset_ingestion import SOURCE, TARGET, make_session

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.comparison_rules import (
    ComparisonRules,
    PairOverrides,
    Rounding,
    RuleSettings,
    TemporalTolerance,
    TemporalUnit,
)
from diffiq.domain.normalization import (
    ColumnRules,
    NormalizationSettings,
    NumericRules,
    TemporalRules,
)
from diffiq.domain.normalization_prepare import NormalizationLimit, NormalizationLimits
from diffiq.domain.sources import SourceFormat
from diffiq.ingestion.delimited_parser import parse_delimited
from diffiq.ingestion.excel_parser import parse_excel
from diffiq.services import comparison_setup
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.dataset_ingestion import DatasetIngestion
from diffiq.services.ingestion_contracts import ExcelErrorPolicy, ExcelSettings


def pinned_inputs(**kwargs):
    owner = "r10-integration"
    selection, _, resources = make_session(owner=owner)
    ingestion = DatasetIngestion(owner, selection, resources, parse_delimited, parse_excel)
    setup = ComparisonSetup(owner, selection, ingestion, **kwargs)
    _ingest(
        selection,
        ingestion,
        SOURCE,
        b"Amount,Day\n100.004,2026-04-01\n100.013,2026-04-01\n100.001,2026-04-01\nbad,2026-04-02\n",
    )
    workbook = Workbook()
    workbook.active.append(("Amount", "Day"))
    workbook.active.append((100.004, date(2026, 4, 1)))
    workbook.active.append((100.013, date(2026, 4, 1)))
    workbook.active.append((100.002, date(2026, 4, 1)))
    workbook.active.append(("#N/A", date(2026, 4, 2)))
    out = BytesIO()
    workbook.save(out)
    selection.submit(TARGET, SourceFormat.EXCEL, "sample.xlsx", out.getvalue())
    ingestion.set_draft(TARGET, ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))
    assert ingestion.ingest(TARGET).diagnostic is None
    setup.schema.refresh()
    amount, day = setup.mapping().suggestions
    for pair in (amount, day):
        setup.save_mapping(pair)
    normalization = (
        NormalizationSettings()
        .with_column(SOURCE, amount.source, ColumnRules(conversion=NumericRules(target="Decimal")))
        .with_column(SOURCE, day.source, ColumnRules(conversion=TemporalRules(target="Date")))
    )
    setup.stage_normalization(normalization)
    setup.apply_normalization()
    return selection, ingestion, setup, amount, day


def test_actual_r09_csv_and_excel_native_values_share_semantics_and_keep_lineage():
    selection, ingestion, setup, amount, day = pinned_inputs()
    rules = RuleSettings(ComparisonRules(absolute="0.009", rounding=Rounding(scale=2)))
    setup.stage_rules(rules)
    setup.apply_rules()
    native = setup.compare_values(day, (0, 0)).result
    assert native.outcome is Outcome.NORMALIZED
    assert native.source.normalized == native.target.normalized
    assert native.source.original.value == "2026-04-01"
    diff = setup.compare_values(amount, (0, 1))
    assert diff.result.outcome is Outcome.TOLERANCE
    assert diff.result.checks == (("Absolute tolerance", True),)
    assert diff.locators()[0]["line_start"] == 2 and diff.locators()[1]["worksheet_row"] == 3
    assert setup.compare_values(amount, (0, 1)).result == diff.result
    assert setup.compare_values(amount, (0, 0)).result.outcome is Outcome.NORMALIZED
    assert setup.compare_values(amount, (2, 2)).result.outcome is Outcome.ROUNDED
    setup.stage_rules(RuleSettings())
    setup.apply_rules()
    assert setup.compare_values(amount, (2, 2)).result.outcome is Outcome.VALUE_MISMATCH
    setup.stage_rules(rules)
    setup.apply_rules()
    both = setup.compare_values(amount, (3, 3)).result
    assert both.outcome is Outcome.ERROR
    assert (both.source.reason, both.target.reason) == (
        "INVALID_NUMERIC_SYNTAX",
        "EXCEL_CELL_ERROR",
    )
    setup.stage_rules(rules.with_pair(day, PairOverrides(nulls_equal=False)))
    setup.apply_rules()
    assert setup.current_probe(amount, (3, 3)).result is both
    assert ingestion.get(SOURCE).dataset.values.to_series().to_list()[0] == "100.004"
    _ingest(selection, ingestion, SOURCE, b"Amount,Day\n100.001,2026-04-01\n")
    assert setup.current_probe(amount, (3, 3)) is None
    with pytest.raises(ValueError, match="current ordinary"):
        setup.compare_values(amount, (0, 0))


def test_reverted_applied_settings_fence_inflight_evaluation(monkeypatch):
    _, _, setup, amount, _ = pinned_inputs()
    original = comparison_setup.evaluate_probe
    started, released = Event(), Event()

    def pause(*args):
        started.set()
        assert released.wait(5)
        return original(*args)

    monkeypatch.setattr(comparison_setup, "evaluate_probe", pause)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(setup.compare_values, amount, (0, 0))
        try:
            assert started.wait(5)
            setup.stage_rules(RuleSettings(ComparisonRules(absolute="1")))
            setup.apply_rules()
            setup.stage_rules(RuleSettings())
            setup.apply_rules()
        finally:
            released.set()
        assert pending.result(5) is None
    assert setup.current_probe(amount, (0, 0)) is None
    setup.set_mode(ComparisonMode.KEYLESS)
    with pytest.raises(ValueError, match="cell evaluator"):
        setup.compare_values(amount, (0, 0))


def test_prescribed_preview_rejects_unadmitted_normalization_work():
    _, _, setup, amount, _ = pinned_inputs(
        normalization_limits=NormalizationLimits(component_cells=2)
    )
    with pytest.raises(NormalizationLimit):
        setup.compare_values(amount, (0, 0))
    assert setup.current_probe(amount, (0, 0)) is None


def test_actual_offset_values_compare_by_elapsed_time_across_dst_and_midnight():
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, b"Time,Amount\n2026-03-08T01:30:00-05:00,001.000\n")
    _ingest(
        selection,
        ingestion,
        TARGET,
        b"Time,Amount\n2026-03-08T06:30:00Z,001.000\n2026-03-08T03:30:00-04:00,1\n2026-03-08T03:30:00.000001-04:00,3\n",
    )
    setup.schema.refresh()
    stamp, amount = setup.mapping().suggestions
    for pair in (stamp, amount):
        setup.save_mapping(pair)
    normalization = NormalizationSettings()
    for side, time_binding, value_binding in (
        (SOURCE, stamp.source, amount.source),
        (TARGET, stamp.target, amount.target),
    ):
        normalization = normalization.with_column(
            side, time_binding, ColumnRules(conversion=TemporalRules(target="Datetime"))
        )
        normalization = normalization.with_column(
            side, value_binding, ColumnRules(conversion=NumericRules(target="Decimal"))
        )
    setup.stage_normalization(normalization)
    setup.apply_normalization()
    setup.stage_rules(
        RuleSettings(
            ComparisonRules(
                temporal=TemporalTolerance(amount="1", unit=TemporalUnit.HOURS),
                absolute="0.01",
                rounding=Rounding(scale=2),
            )
        )
    )
    setup.apply_rules()
    semantic = setup.compare_values(stamp, (0, 0)).result
    assert semantic.outcome is Outcome.NORMALIZED and semantic.difference == 0
    boundary = setup.compare_values(stamp, (0, 1)).result
    assert boundary.outcome is Outcome.TOLERANCE and boundary.difference == 3_600_000_000
    assert setup.compare_values(stamp, (0, 2)).result.outcome is Outcome.VALUE_MISMATCH
    assert setup.compare_values(amount, (0, 0)).result.outcome is Outcome.EXACT
    assert setup.compare_values(amount, (0, 1)).result.outcome is Outcome.NORMALIZED
    assert setup.compare_values(amount, (0, 2)).result.outcome is Outcome.VALUE_MISMATCH
