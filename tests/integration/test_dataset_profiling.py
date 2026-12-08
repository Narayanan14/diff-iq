"""R03 full-population statistics and dataset-version lifecycle."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime
from io import BytesIO
from threading import Event

import pytest
from openpyxl import Workbook
from test_dataset_ingestion import MANUAL, SOURCE, TARGET, make_session, select
from test_excel_ingestion import parse, sheet

from diffiq.domain.dataset import ValueKind
from diffiq.domain.profiling import OriginalValue, profile_dataset
from diffiq.domain.schema_inference import infer_schema
from diffiq.services.dataset_profiling import DatasetProfiling, ProfileUnavailable, ProfilingLimits
from diffiq.services.ingestion_contracts import ExcelErrorPolicy, ExcelSettings


def _sessions(**kwargs):
    selection, ingestion, _ = make_session()
    profiler = DatasetProfiling(
        selection, ingestion, kwargs.pop("limits", ProfilingLimits()), **kwargs
    )
    return selection, ingestion, profiler


def _ingest(selection, ingestion, side, content, *, settings=MANUAL):
    select(selection, side, content)
    ingestion.set_draft(side, settings)
    ingestion.ingest(side)
    dataset = ingestion.get(side).dataset
    assert dataset is not None
    return dataset


def test_defaults_limits_and_full_population_with_original_lineage():
    selection, ingestion, profiler = _sessions()
    data = (
        b"Code,Code,Note\n"
        + b"".join(f'{row},0,""\n'.encode() for row in range(105))
        + b'104,0,""\n'
    )
    original = _ingest(selection, ingestion, SOURCE, data)
    _ingest(selection, ingestion, TARGET, b"A,B\nleft,right\n")
    source = profiler.preview(SOURCE)
    target = profiler.preview(TARGET)
    assert source.values.height == 100 and target.values.height == 1
    assert [col.label for col in source.dataset.columns] == ["Code", "Code", "Note"]
    assert len(set(source.values.columns)) == 3
    assert source.values.row(99) == ("99", "0", "")
    assert source.lineage["line_start"].to_list() == list(range(2, 102))
    assert target.values.rows() == [("left", "right")]
    assert profiler.get(SOURCE).profile is profiler.get(TARGET).profile is None
    profile = profiler.run(SOURCE).profile
    assert profile.row_count == 106 and profile.duplicate_count == 1
    assert profile.columns[0].distinct_count == 105
    assert profile.columns[0].distinct_percentage == 100 * 105 / 106
    assert profile.columns[0].minimum == OriginalValue(ValueKind.TEXT, "0")
    assert profile.columns[0].maximum == OriginalValue(ValueKind.TEXT, "104")
    assert profile.columns[1].minimum.value == "0"
    assert profile.columns[2].shortest == profile.columns[2].longest == 0
    assert profile.columns[2].samples == (OriginalValue(ValueKind.TEXT, ""),) * 5
    assert profiler.preview(SOURCE, 2).values.rows() == [("0", "0", ""), ("1", "0", "")]
    assert profiler.preview(SOURCE, 107).values.height == 106
    assert profiler.get(SOURCE).profile is profile and profiler.get(TARGET).profile is None
    assert ingestion.get(SOURCE).dataset is original
    assert original.lineage.height == original.values.height == 106
    with pytest.raises(ProfileUnavailable, match="between"):
        profiler.preview(SOURCE, 501)


def test_null_empty_and_physical_blank_rows_use_approved_denominators():
    selection, ingestion, profiler = _sessions()
    dataset = _ingest(
        selection,
        ingestion,
        SOURCE,
        b'A,B\n\n,\n,""\n ,Null\n ,"Null"\nX,a\nx,a\n',
        settings=replace(MANUAL, ignore_empty_rows=False),
    )
    assert dataset.values.rows()[:3] == [(None, None), (None, None), (None, "")]
    assert dataset.lineage["physically_blank"].to_list() == [
        True,
        False,
        False,
        False,
        False,
        False,
        False,
    ]
    profile = profiler.run(SOURCE).profile
    assert profile.duplicate_count == 2
    a, b = profile.columns
    assert (a.null_count, a.null_percentage) == (3, 300 / 7)
    assert (a.distinct_count, a.distinct_percentage) == (3, 75.0)
    assert (b.distinct_count, b.distinct_percentage) == (3, 60.0)
    assert (b.shortest, b.longest) == (0, 4)
    assert b.minimum is b.maximum is None
    assert set(b.samples) == {OriginalValue(ValueKind.TEXT, item) for item in ("", "Null", "a")}


def test_excel_native_semantics_errors_and_exact_numeric_bounds(workbook_bytes):
    def row(r, cell, other="same"):
        return f'<row r="{r}">{cell}<c r="B{r}" t="inlineStr"><is><t>{other}</t></is></c></row>'

    cells = [
        '<row r="1"><c r="A1" t="inlineStr"><is><t>Value</t></is></c>'
        '<c r="B1" t="inlineStr"><is><t>Other</t></is></c></row>',
        row(2, '<c r="A2"><v>123</v></c>'),
        row(3, '<c r="A3"><v>123.00</v></c>'),
        row(4, '<c r="A4" t="inlineStr"><is><t>123</t></is></c>'),
        row(5, '<c r="A5" t="e"><v>#DIV/0!</v></c>'),
        row(6, '<c r="A6" t="e"><v>#DIV/0!</v></c>'),
        row(7, '<c r="A7" t="inlineStr"><is><t>#DIV/0!</t></is></c>'),
        row(8, ""),
        row(9, '<c r="A9" t="b"><v>0</v></c>'),
        row(10, '<c r="A10"><v>-0.00</v></c>'),
        row(11, '<c r="A11"><v>0</v></c>'),
        row(12, '<c r="A12" t="inlineStr"><is><t></t></is></c>'),
    ]
    content = sheet(workbook_bytes(), "".join(cells))
    dataset = parse(content, ExcelSettings(errors=ExcelErrorPolicy.PRESERVE))
    original, lineage = dataset.values, dataset.lineage
    profile = profile_dataset(dataset, epoch="1900", work_bytes=2_000_000)
    assert (profile.row_count, profile.duplicate_count, profile.error_row_count) == (11, 2, 2)
    value = profile.columns[0]
    assert value.inferred.mixed
    assert value.null_count == 1 and value.null_percentage == 100 / 11
    assert value.error_count == 2 and value.error_percentage == 200 / 11
    assert value.distinct_count == 6 and value.distinct_percentage == 75
    assert value.shortest == 0 and value.longest == 7
    assert OriginalValue(ValueKind.TEXT, "#DIV/0!") in value.samples
    assert dataset.values.equals(original) and dataset.lineage.equals(lineage)
    assert dataset.lineage["worksheet_row"].to_list() == list(range(2, 13))

    numeric = parse(
        sheet(
            workbook_bytes(),
            "".join(cells[:3])
            + row(50, '<c r="A50"><v>122.9999999999999999999999999999999</v></c>'),
        )
    )
    column = profile_dataset(numeric, epoch="1900", work_bytes=2_000_000).columns[0]
    assert column.minimum.value == "122.9999999999999999999999999999999"
    assert column.maximum.value == "123"
    assert column.inferred.kind is ValueKind.DECIMAL


def test_header_only_and_zero_eligible_type_evidence():
    selection, ingestion, profiler = _sessions()
    dataset = _ingest(selection, ingestion, SOURCE, b"A,B\n")
    assert profiler.preview(SOURCE).values.shape == (0, 2)
    assert all(item.kind is None for item in infer_schema(dataset).values())
    result = profiler.run(SOURCE).profile
    assert result.row_count == result.duplicate_count == result.error_row_count == 0
    for column in result.columns:
        assert column.null_count == column.distinct_count == column.error_count == 0
        assert (
            column.null_percentage is column.distinct_percentage is column.error_percentage is None
        )
        assert column.minimum is column.maximum is column.shortest is column.longest is None
        assert not column.samples
    _ingest(selection, ingestion, SOURCE, b"A,B\n,X\n,Y\n")
    a = profiler.run(SOURCE).profile.columns[0]
    assert (a.null_count, a.null_percentage, a.distinct_count, a.distinct_percentage) == (
        2,
        100,
        0,
        None,
    )


def test_lifecycle_drafts_reingestion_replacement_and_isolation():
    selection, ingestion, profiler = _sessions()
    isolated, isolated_ingestion, other_profiler = _sessions()
    with pytest.raises(ProfileUnavailable, match="Ingest"):
        profiler.run(SOURCE)
    initial = _ingest(selection, ingestion, SOURCE, b"A,B\n1,2\n3,4\n")
    _ingest(selection, ingestion, TARGET, b"C,D\n5,6\n")
    src = profiler.run(SOURCE).profile
    tgt = profiler.run(TARGET).profile
    _ingest(isolated, isolated_ingestion, SOURCE, b"A,B\n1,2\n3,4\n")
    assert other_profiler.get(SOURCE).profile is None
    with pytest.raises(ProfileUnavailable):
        other_profiler.run(SOURCE, version=initial.identity.version)
    ingestion.set_draft(SOURCE, replace(MANUAL, footer_rows=1))
    assert profiler.get(SOURCE).profile is src
    ingestion.discard_draft(SOURCE)
    assert profiler.get(SOURCE).profile is src
    ingestion.set_draft(SOURCE, replace(MANUAL, footer_rows=1))
    ingestion.apply_and_reingest(SOURCE)
    assert profiler.get(SOURCE).profile is None
    assert profiler.preview(SOURCE).values.rows() == [("1", "2")]
    assert profiler.run(SOURCE).profile.version != src.version
    assert profiler.get(TARGET).profile is tgt
    selection.remove(SOURCE)
    assert profiler.get(SOURCE).profile is None and profiler.get(TARGET).profile is tgt
    with pytest.raises(ProfileUnavailable):
        profiler.preview(SOURCE)


def test_superseded_completion_never_publishes():
    started, release = Event(), Event()

    def delayed(dataset, limits):
        started.set()
        assert release.wait(timeout=5)
        return profile_dataset(dataset, epoch="1900", work_bytes=limits.work_bytes)

    selection, ingestion, profiler = _sessions(compute=delayed)
    _ingest(selection, ingestion, SOURCE, b"A,B\nold,data\n")
    _ingest(selection, ingestion, TARGET, b"C,D\nuntouched,data\n")
    with ThreadPoolExecutor(max_workers=1) as executor:
        old = executor.submit(profiler.run, SOURCE)
        try:
            assert started.wait(timeout=5)
            assert profiler.get(SOURCE).busy
            with pytest.raises(ProfileUnavailable, match="active"):
                profiler.run(TARGET)
            current = _ingest(selection, ingestion, SOURCE, b"A,B\nnew,data\n")
            assert profiler.get(SOURCE).profile is None
        finally:
            release.set()
        assert old.result(timeout=5).profile is None
    assert not profiler.get(SOURCE).busy
    assert profiler.run(SOURCE).profile.version == current.identity.version


def test_failures_preserve_dataset_and_payload_limit_is_independent():
    def fail(dataset, limits):
        raise ValueError("private input value")

    selection, ingestion, profiler = _sessions(compute=fail)
    dataset = _ingest(selection, ingestion, SOURCE, b"A,B\noriginal,value\n")
    outcome = profiler.run(SOURCE)
    assert outcome.diagnostic.code == "PROFILE_FAILED"
    assert "private input value" not in outcome.diagnostic.message
    assert ingestion.get(SOURCE).dataset is dataset
    assert not profiler.get(SOURCE).busy
    bounded = DatasetProfiling(selection, ingestion, ProfilingLimits(preview_bytes=1, work_bytes=1))
    preview = bounded.preview(SOURCE)
    assert preview.limited and preview.values.shape == (0, 2)
    outcome = bounded.run(SOURCE)
    assert outcome.diagnostic.code == "PROFILE_LIMIT" and outcome.profile is None
    assert ingestion.get(SOURCE).dataset is dataset


def test_excel_equivalence_preserves_style_and_temporal_originals():
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Visible Sheet"
    ws.append(["Value", "When"])
    ws.append([123, datetime(2025, 1, 2, 12)])
    ws.append([123, datetime(2025, 1, 2, 12)])
    ws["A3"].number_format = "#,##0.00"
    ws["B3"].number_format = "yyyy-mm-dd hh:mm:ss"
    ws.append([124, datetime(2025, 1, 2, 9)])
    stream = BytesIO()
    workbook.save(stream)
    workbook.close()
    dataset = parse(stream.getvalue())
    result = profile_dataset(dataset, epoch="1900", work_bytes=2_000_000)
    assert result.duplicate_count == 1
    assert all(column.distinct_count == 2 for column in result.columns)
    when = result.columns[1]
    assert when.inferred.kind is ValueKind.DATETIME
    assert when.minimum == OriginalValue(ValueKind.DATETIME, "45659.375")
    assert when.maximum == OriginalValue(ValueKind.DATETIME, "45659.5")
    native = dataset.values[dataset.columns[0].internal_id]
    assert native[0]["style_id"] != native[1]["style_id"]


def test_excel_iso_temporal_order_equivalence_and_unsupported_mixed_offsets(workbook_bytes):
    columns = ["Date", "Time", "Timestamp", "Mixed timestamps"]
    headers = "".join(
        f'<c r="{letter}1" t="inlineStr"><is><t>{label}</t></is></c>'
        for letter, label in zip("ABCD", columns, strict=True)
    )
    stamps = [
        ("1900-02-28", "12:00:00.0000000001", "1900-02-28T23:00:00Z", "2025-01-02T12:00:00"),
        ("1900-03-01", "12:00:00.0000000002", "1900-03-01T00:00:00+01:00", "2025-01-02T12:00:00Z"),
        ("1900-03-01", "12:00:00.0000000002", "1900-03-01T01:00:00+02:00", "2025-01-02T12:00:00Z"),
    ]
    rows = [f'<row r="1">{headers}</row>']
    for row, values in enumerate(stamps, 2):
        cells = "".join(
            f'<c r="{letter}{row}" t="d"><v>{value}</v></c>'
            for letter, value in zip("ABCD", values, strict=True)
        )
        rows.append(f'<row r="{row}">{cells}</row>')
    dataset = parse(sheet(workbook_bytes(), "".join(rows)))
    profile = profile_dataset(dataset, epoch="1900", work_bytes=2_000_000)
    day, hour, timestamp, mixed = profile.columns
    assert profile.duplicate_count == 1
    assert day.minimum == OriginalValue(ValueKind.DATE, "1900-02-28")
    assert day.maximum == OriginalValue(ValueKind.DATE, "1900-03-01")
    assert hour.minimum == OriginalValue(ValueKind.TIME, "12:00:00.0000000001")
    assert hour.maximum == OriginalValue(ValueKind.TIME, "12:00:00.0000000002")
    assert timestamp.distinct_count == 1
    assert mixed.distinct_count == 2 and mixed.minimum is mixed.maximum is None
