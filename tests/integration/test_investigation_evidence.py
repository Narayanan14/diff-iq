"""Independent R13 detail checks against genuine retained runs."""

from fractions import Fraction

import pytest
from test_comparison_probe import pinned_inputs
from test_headless_reconciliation import result_for
from test_paired_matching import decimal_columns, rule_settings
from test_reconciliation_preparation import apply_normalization, csv_pair

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.comparison_rules import ComparisonRules, Rounding
from diffiq.domain.duplicates import PreparationErrorPolicy
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.normalization import ColumnRules, NormalizationSettings, TemporalRules
from diffiq.domain.normalization_prepare import CellState
from diffiq.domain.sources import Side
from diffiq.services.investigation_evidence import (
    VALUE_WINDOW,
    RecordFields,
    original_value_window,
    pair_cells,
    pair_detail,
    record_detail,
    record_fields,
)


def test_pinned_numeric_explanations_and_multiline_originals():
    setup = csv_pair(
        b'amount,note\n-100,"one\ntwo"\n0,x\n0,y\n100.004,z\nBAD,z\n',
        b'amount,note\n-90,"one\ntwo"\n1,x\n0,y\n100.013,z\n3,W\n',
    )
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    amount, note = setup.mapping().suggestions
    decimal_columns(setup, (amount,))
    rule_settings(setup, ComparisonRules(absolute="0.009", rounding=Rounding(scale=2)))
    result = result_for(setup)
    numeric = [result.explain_cell(i, 0) for i in range(5)]
    assert [cell.signed_difference for cell in numeric] == [10, 1, 0, Fraction(9, 1000), None]
    assert [cell.signed_percent for cell in numeric[:3]] == [10, None, 0]
    assert (
        numeric[3].outcome is Outcome.TOLERANCE and numeric[3].rounded[0] != numeric[3].rounded[1]
    )
    assert numeric[4].source.state is CellState.FAILED
    detail = pair_detail(result, 4)
    assert detail.outcome is RecordOutcome.ERROR and detail.mismatches == 1
    assert [item.outcome for item in pair_cells(result, 4, 0, 10, mismatched_only=True).items] == [
        Outcome.VALUE_MISMATCH
    ]
    original = pair_detail(result, 0).source
    assert original.reference.location.record == 2
    assert (original.reference.location.line_start, original.reference.location.line_end) == (2, 3)
    fields = record_fields(
        result, Side.SOURCE, original.reference.record_id, RecordFields.ORIGINAL, 1, 1
    )
    assert fields.total == 2
    assert fields.items[0].operand.original.value in ("one\ntwo", "one\r\ntwo")
    assert fields.items[0].operand.column == note.source


def test_typed_excel_diagnostic_keeps_original_cell_and_pair():
    _, _, setup, amount, _ = pinned_inputs()
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    result = result_for(setup)
    detail = record_detail(result, Side.TARGET, 5)
    fields = record_fields(result, Side.TARGET, 5, RecordFields.ERRORS, 0, 10)
    assert detail.reference.worksheet and detail.reference.filename.endswith(".xlsx")
    assert detail.outcome is RecordOutcome.ERROR and detail.pair_id is not None
    assert fields.total == detail.diagnostic_count == 1
    field = fields.items[0]
    assert field.operand.column == amount.target
    assert field.operand.original.value == "#N/A"
    assert field.operand.state is CellState.EXCEL_ERROR and field.primary_error
    assert field.location.cell == f"{chr(64 + amount.target.position)}5"


def test_keyless_rejects_pair_detail():
    setup = csv_pair(b"v\na\n", b"v\nb\n")
    setup.set_mode(ComparisonMode.KEYLESS)
    result = result_for(setup)
    with pytest.raises(ValueError, match="established pair"):
        pair_cells(result, 0, 0, 10)


def test_prepared_calendar_difference_is_signed_and_keeps_original_display():
    setup = csv_pair(b"d,tag\n03/04/2024,a\n", b"d,tag\n2024-04-01,a\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    day, _ = setup.mapping().suggestions
    apply_normalization(
        setup,
        NormalizationSettings()
        .with_column(
            Side.SOURCE,
            day.source,
            ColumnRules(conversion=TemporalRules(target="Date", format="%d/%m/%Y")),
        )
        .with_column(Side.TARGET, day.target, ColumnRules(conversion=TemporalRules(target="Date"))),
    )
    result = result_for(setup)
    cell = result.explain_cell(0, 0)
    assert cell.outcome is Outcome.VALUE_MISMATCH
    assert cell.signed_difference == -2 and cell.difference == 2
    assert cell.difference_unit == "calendar days" and cell.signed_percent is None
    assert cell.source.original.value == "03/04/2024"
    assert cell.source.prepared_value == "2024-04-03"


def test_wide_original_text_remains_accessible_in_bounded_chunks():
    text = "x" * 280_000 + "end"
    setup = csv_pair(b"id,value\na,small\n", f"id,value\na,small\nb,{text}\n".encode())
    setup.set_mode(ComparisonMode.ROW_POSITION)
    result = result_for(setup)
    original = record_detail(result, Side.TARGET, 3)
    assert original.outcome is RecordOutcome.TARGET_ONLY and original.working_position == 2
    with pytest.raises(ValueError, match="display budget"):
        record_fields(result, Side.TARGET, 3, RecordFields.ORIGINAL, 0, 10)
    column = result.plan.target.original.columns[1].internal_id
    windows = [
        original_value_window(result, Side.TARGET, 3, column, prepared_value=False, offset=offset)
        for offset in range(0, len(text), VALUE_WINDOW)
    ]
    assert all(window.characters == len(text) for window in windows)
    assert "".join(window.text for window in windows) == text
