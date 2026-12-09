"""Independent R09 typed preparation oracles."""

from datetime import date, datetime
from io import BytesIO

import pytest
from openpyxl import Workbook
from test_comparison_setup import _ingest, _session
from test_dataset_ingestion import SOURCE
from test_excel_ingestion import parse

from diffiq.domain.duplicates import column_choices
from diffiq.domain.normalization import (
    BooleanPreset,
    BooleanRules,
    Case,
    EffectiveRule,
    GlobalRules,
    Grouping,
    NullRules,
    NumericRules,
    Role,
    TemporalRules,
    UnicodeForm,
    Whitespace,
)
from diffiq.domain.normalization_prepare import (
    NormalizationLimit,
    NormalizationLimits,
    prepare_columns,
)
from diffiq.services.ingestion_contracts import ExcelErrorPolicy, ExcelSettings


def prepare_csv(data, rules=GlobalRules(), conversion=None):
    selection, ingestion, setup = _session()
    _ingest(selection, ingestion, SOURCE, data)
    dataset = ingestion.get(SOURCE).dataset
    rule = EffectiveRule(setup.duplicates.choices(SOURCE)[0], (Role.DEDUP_KEY,), rules, conversion)
    return dataset, prepare_columns(dataset, (rule,), epoch="1900")


def test_string_order_and_distinct_null_states():
    raw = 'X,Y\n"  Ａ　 ß  ",keep\n"  N/A ",keep\nN/A,keep\n"",keep\n"  ",keep\n,keep\n'.encode()
    rules = GlobalRules(
        unicode=UnicodeForm.NFKC,
        trim=True,
        whitespace=Whitespace.COLLAPSE,
        case=Case.FOLD,
        nulls=NullRules(literals=("N/A",), empty=True),
    )
    original, prep = prepare_csv(raw, rules)
    assert original.values.to_series().to_list() == ["  Ａ　 ß  ", "  N/A ", "N/A", "", "  ", None]
    assert prep.columns[0].cells["value"].to_list() == ["a ss", "n/a", None, None, "", None]
    assert prep.columns[0].cells["state"].to_list() == [
        "PREPARED",
        "PREPARED",
        "NORMALIZED_NULL",
        "NORMALIZED_NULL",
        "PREPARED",
        "ORIGINAL_NULL",
    ]
    transformed = rules.model_copy(
        update={"nulls": NullRules(literals=("N/A",), transformed=True, whitespace_only=True)}
    )
    _, other = prepare_csv(raw, transformed)
    assert other.columns[0].cells["reason"].to_list() == [
        None,
        "TRANSFORMED_NULL_TOKEN",
        "TRANSFORMED_NULL_TOKEN",
        None,
        "WHITESPACE_ONLY",
        None,
    ]
    assert original.values.width == 2 and len(prep.columns) == 1


@pytest.mark.parametrize(
    "rules,text,expected",
    [
        (GlobalRules(unicode=UnicodeForm.NFC), "e\u0301", "é"),
        (GlobalRules(unicode=UnicodeForm.NFD), "é", "e\u0301"),
        (GlobalRules(unicode=UnicodeForm.NFKD), "①", "1"),
        (GlobalRules(case=Case.UPPER), "ß", "SS"),
        (GlobalRules(case=Case.LOWER), "AbC", "abc"),
        (GlobalRules(trim=True), "  x  ", "x"),
        (GlobalRules(whitespace=Whitespace.REMOVE), " a\tb\u200b ", "ab\u200b"),
    ],
)
def test_individual_string_operations(rules, text, expected):
    _, prepared = prepare_csv(f'X,Y\n"{text}",guard\n'.encode(), rules)
    assert prepared.columns[0].cells["value"].to_list() == [expected]


def test_exact_numeric_grammar_and_bounds():
    domain = "9" * 38
    raw = (
        f'X,Y\n"12,34,567.1200",a\n"12,34",a\n{domain},a\n{domain}9,a\n'
        "1e-38,a\n1e-39,a\n1e129,a\nINF,a\n00123,a\n"
    ).encode()
    dataset, prepared = prepare_csv(
        raw,
        conversion=NumericRules(
            target="Decimal",
            separator=",",
            grouping=Grouping.INDIAN,
            scientific=True,
        ),
    )
    frame = prepared.columns[0].cells
    assert frame["value"].to_list() == [
        "1234567.12",
        None,
        domain,
        None,
        "1E-38",
        None,
        None,
        None,
        "123",
    ]
    assert frame["reason"].to_list() == [
        None,
        "INVALID_NUMERIC_GROUPING",
        None,
        "NUMERIC_OUT_OF_RANGE",
        None,
        "NUMERIC_OUT_OF_RANGE",
        "NUMERIC_EXPONENT_LIMIT",
        "NONFINITE_NUMBER",
        None,
    ]
    assert dataset.values.to_series()[-1] == "00123"
    assert not prepare_csv(raw)[1].columns
    _, integers = prepare_csv(
        b'X,Y\n"1.234,00",a\n"1,25",a\n1e3,a\n2e-1,a\n',
        conversion=NumericRules(target="Integer", decimal=",", separator=".", scientific=True),
    )
    assert integers.columns[0].cells["value"].to_list() == ["1234", None, "1E+3", None]
    _, strict = prepare_csv(b"X,Y\n1e3,a\n", conversion=NumericRules(target="Integer"))
    assert strict.columns[0].cells["reason"][0] == "SCIENTIFIC_NOT_ENABLED"


def test_temporal_ambiguity_no_fallback_and_microsecond_limit():
    rows = b"X,Y\n2026-02-13,x\n13/02/2026,x\n01/02/2026,x\n2026-02-14T04:30:00Z,x\n2026-02-14T04:30:00.000001000Z,x\n2026-02-14T04:30:00.0000001Z,x\n"
    _, prepared = prepare_csv(
        rows, conversion=TemporalRules(target="Date", target_zone="America/New_York")
    )
    data = prepared.columns[0]
    assert data.cells["value"].to_list() == [
        "2026-02-13",
        "2026-02-13",
        None,
        "2026-02-13",
        "2026-02-13",
        None,
    ]
    assert data.cells["reason"].to_list()[2::3] == [
        "AMBIGUOUS_TEMPORAL_FORMAT",
        "TEMPORAL_PRECISION",
    ]
    assert data.observed_formats == ("%d/%m/%Y", "ISO date", "ISO datetime (with offset)")
    raw = b"X,Y\n01/02/2026,x\n2026-02-01,x\n"
    left = prepare_csv(raw, conversion=TemporalRules(target="Date", format="%d/%m/%Y"))[1]
    right = prepare_csv(raw, conversion=TemporalRules(target="Date", format="%m/%d/%Y"))[1]
    assert left.columns[0].cells["value"].to_list() == ["2026-02-01", None]
    assert right.columns[0].cells["value"].to_list() == ["2026-01-02", None]
    assert right.columns[0].cells["reason"][1] == "EXPLICIT_FORMAT_MISMATCH"


def test_naive_and_aware_dst_instants_and_determinism():
    raw = b"X,Y\n2026-11-01T01:30:00,x\n2026-03-08T02:30:00,x\n2026-12-01T01:30:00,x\n2026-12-01T06:30:00Z,x\n"
    cfg = TemporalRules(target="Datetime", source_zone="America/New_York", target_zone="+02:00")
    dataset, prepared = prepare_csv(raw, conversion=cfg)
    column = prepared.columns[0]
    cells = column.cells
    assert cells["reason"].to_list() == [
        "AMBIGUOUS_LOCAL_TIME",
        "NONEXISTENT_LOCAL_TIME",
        None,
        None,
    ]
    assert cells["value"].to_list()[2:] == ["2026-12-01T08:30:00.000000+02:00"] * 2
    assert cells["key"].to_list()[2:] == ["instant:2026-12-01T06:30:00.000000+00:00"] * 2
    assert cells.equals(prepare_columns(dataset, (column.rule,), epoch="1900").columns[0].cells)
    naive = prepare_csv(raw, conversion=TemporalRules(target="Datetime", as_instant=True))[1]
    assert naive.columns[0].cells["reason"][0] == "SOURCE_TIMEZONE_REQUIRED"
    local = prepare_csv(raw, conversion=TemporalRules(target="Datetime"))[1]
    assert local.columns[0].cells["key"][0].startswith("local:")
    details = prepared.diagnostic_page(column.rule.column.internal_id, 0, 1)
    assert details.row(0, named=True)["original"] == "2026-11-01T01:30:00"
    with pytest.raises(NormalizationLimit, match="work budget"):
        prepare_columns(
            dataset, (column.rule,), epoch="1900", limits=NormalizationLimits(component_cells=1)
        )


def test_boolean_native_numeric_and_text_remain_distinct():
    workbook = Workbook()
    workbook.active.title = "Visible Sheet"
    for values in (
        ("X", "Guard"),
        (True, "old"),
        (2, "old"),
        ("2", "old"),
        (" YES ", "old"),
        ("no", "old"),
        ("#N/A", "old"),
        (None, "old"),
    ):
        workbook.active.append(values)
    out = BytesIO()
    workbook.save(out)
    dataset = parse(out.getvalue(), ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))
    rule = EffectiveRule(
        column_choices(dataset)[0],
        (Role.DEDUP_KEY,),
        GlobalRules(trim=True),
        BooleanRules(preset=BooleanPreset.YES_NO, ignore_case=True, true_numbers=("2",)),
    )
    cells = prepare_columns(dataset, (rule,), epoch="1900").columns[0].cells
    assert cells["value"].to_list() == ["true", "true", None, "true", "false", None, None]
    assert cells["state"].to_list() == [
        "PREPARED",
        "PREPARED",
        "CONVERSION_ERROR",
        "PREPARED",
        "PREPARED",
        "EXCEL_CELL_ERROR",
        "ORIGINAL_NULL",
    ]


def test_native_excel_date_and_datetime_preserve_their_calendar_values():
    workbook = Workbook()
    workbook.active.title = "Visible Sheet"
    workbook.active.append(("When", "Guard"))
    workbook.active.append((date(2026, 2, 13), "old"))
    workbook.active.append((datetime(2026, 2, 13, 12), "old"))
    out = BytesIO()
    workbook.save(out)
    dataset = parse(out.getvalue(), ExcelSettings())
    rule = EffectiveRule(
        column_choices(dataset)[0], (Role.ORDER,), GlobalRules(), TemporalRules(target="Datetime")
    )
    result = prepare_columns(dataset, (rule,), epoch="1900").columns[0]
    assert result.cells["value"].to_list() == [
        "2026-02-13T00:00:00.000000",
        "2026-02-13T12:00:00.000000",
    ]
    assert result.observed_formats == ("Excel native",)
