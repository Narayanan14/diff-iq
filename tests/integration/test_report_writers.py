"""Independent E0057 read-back and lifecycle checks for R14-AC-001–009, 012–017."""

import csv
import io
import json
from dataclasses import replace
from datetime import UTC
from hashlib import sha256
from zipfile import ZipFile

import pytest
from openpyxl import load_workbook
from test_export_foundation import settings
from test_investigation_projections import publish
from test_reconciliation_preparation import csv_pair

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.sources import Side
from diffiq.infrastructure.reports import excel_report
from diffiq.infrastructure.reports.csv_report import CsvReportWriter, decode_text
from diffiq.infrastructure.reports.excel_report import ExcelReportWriter
from diffiq.infrastructure.reports.json_report import JsonReportWriter
from diffiq.services.export_service import ExportFailure, ExportRejected, ExportStage
from diffiq.services.export_settings import (
    CsvOptions,
    ExcelOptions,
    ExportIntent,
    ExportSettings,
    JsonOptions,
    RecordLayout,
    ReportFormat,
    ReportType,
    Values,
    applicable_sections,
    preset,
)
from diffiq.services.export_settings import (
    ReportSection as S,
)
from diffiq.services.investigation_pairs import PairQuery, PairView


def generate(setup, result, options, writer):
    state = setup.exports.generate(ExportIntent(result.execution_id, options), writer)
    assert state.stage is ExportStage.READY, state
    return state.bundle, {
        info.name: setup.exports.download(state.generation_id, info.id)[1]
        for info in state.bundle.artifacts
    }


@pytest.fixture
def positional():
    setup = csv_pair(
        b'id,value\n001,"=1+1"\n002,""\n003,\n004,"keep"\n',
        b'id,value\n001,"other"\n002,\n003,""\n004,"keep"\n',
    )
    setup.set_mode(ComparisonMode.ROW_POSITION)
    return setup, publish(setup)


@pytest.mark.parametrize("mode", list(ComparisonMode))
@pytest.mark.parametrize("kind", [ReportType.SUMMARY, ReportType.DETAILED, ReportType.DISCREPANCY])
@pytest.mark.parametrize("writer", [JsonReportWriter(), CsvReportWriter(), ExcelReportWriter()])
def test_presets_preserve_canonical_summary(mode, kind, writer):
    setup = csv_pair(b"id,value\n1,same\n2,old\n", b"id,value\n1,same\n2,new\n")
    setup.set_mode(mode)
    if mode is ComparisonMode.KEY_BASED:
        setup.set_keys(setup.mapping().suggestions[:1], invalid_policy=InvalidKeyPolicy.EXCLUDE)
    result = publish(setup)
    sections = preset(kind, applicable_sections(mode, deduplication=False))
    options = ExportSettings(kind, writer.format, sections)
    bundle, files = generate(setup, result, options, writer)
    assert bundle.preview.metadata.verdict == result.summary.acceptance.verdict
    expected = 100 / 3 if mode is ComparisonMode.KEYLESS else 50
    if writer.format is ReportFormat.JSON:
        report = json.loads(next(iter(files.values())))
        assert report["execution"]["verdict"] == result.summary.acceptance.verdict
        assert set(report["sections"]) == sections
        summary = report["sections"]["summary"]["entries"][0]
        assert summary["counts"]["exact_matches"] == 1
        assert summary["overall_rate"]["value"] == pytest.approx(expected)
        if mode is ComparisonMode.KEYLESS:
            assert summary["compared_pairs"]["status"] == "NOT_APPLICABLE"
            assert "value" not in summary["compared_pairs"]
    elif writer.format is ReportFormat.CSV:
        lines = list(csv.DictReader(io.StringIO(files["summary.csv"].decode("utf-8-sig"))))
        metrics = {line["Field"]: line for line in lines if line["Row Kind"] == "aggregate"}
        assert metrics["counts.exact_matches"]["Value"] == "1"
        assert metrics["overall_rate"]["Value"] == (
            "100/3" if mode is ComparisonMode.KEYLESS else "50"
        )
    else:
        book = load_workbook(io.BytesIO(next(iter(files.values()))))
        sheet = book["Overview"]
        overview = {entry[0]: entry[1] for entry in sheet.values}
        assert overview["Exact Matches"] == 1
        assert overview["Overall Match Rate"] == pytest.approx(expected)
        assert "Export Coverage" in book
        assert len(sheet._charts) == 1
        series = sheet._charts[0].series[0]
        assert series.val.numRef.numCache.pt[0].v == 1
        if mode is ComparisonMode.KEYLESS:
            assert "Mismatched Cells" not in book


@pytest.mark.parametrize("layout", list(RecordLayout))
def test_excel_layouts_safety_and_small_row_split(positional, layout, monkeypatch):
    setup, result = positional
    monkeypatch.setattr(excel_report, "MAX_ROWS", 4)
    _, files = generate(
        setup,
        result,
        settings(
            S.RECORDS,
            S.CELLS,
            format=ReportFormat.EXCEL,
            values=Values.BOTH,
            layout=layout,
            options=ExcelOptions(False),
        ),
        ExcelReportWriter(),
    )
    content = next(iter(files.values()))
    book = load_workbook(io.BytesIO(content))
    assert "Evaluated Records 2" in book
    records = book["Evaluated Records"]
    header, *data = records.values
    assert "Source Record ID" in header
    assert "Target Filename" in header
    assert ("Mismatch Count" in header) is (layout is not RecordLayout.SIDE_BY_SIDE)
    assert ("Source value [2] (Original)" in header) is (layout is not RecordLayout.SUMMARY)
    assert len(data) == 3 and book["Evaluated Records 2"].max_row == 2
    assert records.freeze_panes == "A2" and records.auto_filter.ref
    assert not book["Overview"]._charts
    cells = book["Mismatched Cells"]
    columns = {value: i + 1 for i, value in enumerate(next(cells.values))}
    values = [cells.cell(row, columns["Source Value (Original)"]) for row in range(2, 5)]
    assert [cell.value for cell in values] == ["=1+1", r"\E", r"\N"]
    assert all(cell.data_type == "s" and cell.hyperlink is None for cell in values)
    with ZipFile(io.BytesIO(content)) as archive:
        assert all("externalLinks/" not in name for name in archive.namelist())


@pytest.mark.parametrize(
    "delimiter,encoding",
    [(",", "utf-8-sig"), ("\t", "utf-16"), ("|", "utf-8"), (";", "cp1252"), ("§", "utf-8")],
)
def test_csv_dialects_manifest_and_individual_provenance(delimiter, encoding):
    payload = 'id,value\n001,"  =1+1"\n002,""\n003,\n004,\\N\n005,"a§c,""é""\nline"\n'.encode()
    setup = csv_pair(payload, payload)
    setup.set_mode(ComparisonMode.ROW_POSITION)
    result = publish(setup)
    bundle, files = generate(
        setup,
        result,
        settings(S.RECORDS, format=ReportFormat.CSV, options=CsvOptions(delimiter, encoding)),
        CsvReportWriter(),
    )
    detail = files["evaluated_records.csv"]
    assert detail.startswith(b"\xef\xbb\xbf") == (encoding == "utf-8-sig")
    decoded = detail.decode(encoding)
    assert decoded.endswith("\r\n")
    data = list(csv.DictReader(io.StringIO(decoded, newline=""), delimiter=delimiter))
    assert json.loads(data[0]["Report Metadata"])["execution"]["execution_id"] == str(
        result.execution_id
    )
    raw = [line["Source value [2] (Original)"] for line in data[1:]]
    assert raw[0] == "'  =1+1"
    assert [decode_text(value, raw=False) for value in raw] == [
        "  =1+1",
        "",
        None,
        r"\N",
        'a§c,"é"\nline',
    ]
    assert all(
        line["Source Side"] == Side.SOURCE.value and line["Target Side"] == Side.TARGET.value
        for line in data[1:]
    )
    name = next(name for name in files if name.endswith(".zip"))
    with ZipFile(io.BytesIO(files[name])) as zip_file:
        assert zip_file.namelist() == ["execution.csv", "evaluated_records.csv", "manifest.json"]
        manifest = json.loads(zip_file.read("manifest.json"))
        assert manifest["generation_id"] == str(bundle.generation_id)
        for file in manifest["files"]:
            section = file["filename"]
            assert zip_file.read(section) == files[section]
            assert file["bytes"] == len(files[section])
            assert file["sha256"] == sha256(files[section]).hexdigest()
        assert manifest["files"][1]["record_count"] == 5


def test_csv_raw_acknowledgement_and_failed_replacement(positional):
    setup, result = positional
    with pytest.raises(ValueError, match="Acknowledge"):
        CsvOptions(raw=True)
    with pytest.raises(ValueError, match="supported by"):
        CsvOptions("界", "cp1252")
    options = settings(
        S.RECORDS,
        format=ReportFormat.CSV,
        options=CsvOptions(raw=True, acknowledge_raw=True, package=False),
    )
    prior, files = generate(setup, result, options, CsvReportWriter())
    assert not any(name.endswith(".zip") for name in files)
    data = list(csv.DictReader(io.StringIO(files["evaluated_records.csv"].decode("utf-8-sig"))))
    assert data[1]["Source value [2] (Original)"] == "=1+1"

    class Corrupt(CsvReportWriter):
        def validate(self, report, artifacts):
            super().validate(report, artifacts[:-1])

    failure = setup.exports.generate(ExportIntent(result.execution_id, options), Corrupt())
    assert failure.failure is ExportFailure.INVALID_ARTIFACT
    assert setup.exports.bundle().generation_id == prior.generation_id
    for info in prior.artifacts:
        assert setup.exports.download(prior.generation_id, info.id)[1] == files[info.name]


def test_json_filtered_selection_and_stale_metadata(positional):
    setup, result = positional
    setup.set_mode(ComparisonMode.KEYLESS)
    intent = ExportIntent.from_investigation(
        result.execution_id,
        ReportFormat.JSON,
        S.RECORDS,
        PairQuery(PairView.RECORDS, source_record=3),
        Values.BOTH,
    )
    options = replace(intent.settings, options=JsonOptions(pretty=False))
    _, files = generate(setup, result, options, JsonReportWriter())
    content = next(iter(files.values()))
    assert b"\n" not in content
    report = json.loads(content)
    assert report["schema_version"] == 1
    assert report["execution"]["warnings"] == ["The selected result is stale."]
    assert report["execution"]["comparison_mode"] == ComparisonMode.ROW_POSITION
    (record,) = report["sections"]["evaluated_records"]["entries"]
    assert record["source"]["values"][1]["original"] == ""
    assert record["target"]["values"][1]["original"] is None
    assert report["coverage"][1]["entries"]["available"] == 4
    assert report["coverage"][1]["entries"]["selected"] == 1


def test_writer_failure_keeps_session_result_and_previous_bundle(positional, monkeypatch):
    setup, result = positional
    bundle, _ = generate(setup, result, settings(S.SUMMARY), JsonReportWriter())
    monkeypatch.setattr(excel_report, "MAX_TEXT", 10)
    request = ExportIntent(result.execution_id, settings(S.CELLS, format=ReportFormat.EXCEL))
    failure = setup.exports.generate(request, ExcelReportWriter())
    assert failure.failure is ExportFailure.INVALID_REQUEST
    assert "Excel cell text limit" in failure.message
    assert setup.exports.bundle().generation_id == bundle.generation_id
    other, _ = csv_pair(b"id\n1\n", b"id\n1\n"), None
    with pytest.raises(ExportRejected):
        other.exports.download(bundle.generation_id, bundle.artifacts[0].id)


def test_retained_error_pairs_keep_other_cell_outcomes_and_lineage():
    from test_comparison_probe import pinned_inputs

    from diffiq.domain.duplicates import PreparationErrorPolicy

    _, _, setup, _, _ = pinned_inputs()
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    result = publish(setup)
    _, files = generate(
        setup,
        result,
        settings(S.ERROR_PAIR_CELLS, S.ERRORS, values=Values.BOTH),
        JsonReportWriter(),
    )
    sections = json.loads(next(iter(files.values())))["sections"]
    amount, day = sections["retained_error_pair_cells"]["entries"]
    assert amount["pair"]["pair_id"] == day["pair"]["pair_id"]
    assert amount["pair"]["source"]["reference"]["location"]["line_start"] == 5
    assert amount["pair"]["target"]["reference"]["location"]["worksheet_row"] == 5
    assert amount["target"]["original"] == {"$type": "excel_error", "value": "#N/A"}
    assert amount["target"]["reason"] == "EXCEL_CELL_ERROR"
    assert day["source"]["prepared_text"] == "2026-04-02"
    assert day["outcome"] != amount["outcome"]
    assert len(sections["conversion_errors"]["entries"]) == 2


def test_exact_json_encodings_and_strict_nonfinite_rejection():
    from datetime import datetime
    from decimal import Decimal
    from fractions import Fraction

    from diffiq.infrastructure.reports.encoding import dump

    payload = json.loads(
        dump(
            (
                None,
                True,
                "",
                "0001",
                10**20,
                Decimal("1.00000000000000001"),
                Fraction(1, 3),
                datetime(2026, 12, 15, tzinfo=UTC),
            )
        )
    )
    assert payload[:4] == [None, True, "", "0001"]
    assert payload[4] == {"$type": "integer", "value": "100000000000000000000"}
    assert payload[5] == {"$type": "decimal", "value": "1.00000000000000001"}
    assert payload[6] == {"$type": "rational", "value": ["1", "3"]}
    assert payload[7] == {"$type": "datetime", "value": "2026-12-15T00:00:00+00:00"}
    with pytest.raises(ExportRejected):
        dump(float("nan"))


def test_zero_rates_and_chart_suppression():
    setup = csv_pair(b"id,v\n", b"id,v\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    result = publish(setup)
    _, files = generate(setup, result, settings(S.SUMMARY), JsonReportWriter())
    document = json.loads(next(iter(files.values())))
    (summary,) = document["sections"]["summary"]["entries"]
    assert summary["overall_rate"] == {
        "status": "UNDEFINED",
        "reason": "No overall comparison units.",
        "numerator": 0,
        "denominator": 0,
    }
    assert summary["compared_pairs"] == {"status": "DEFINED", "value": 0}
    _, files = generate(
        setup,
        result,
        settings(S.SUMMARY, format=ReportFormat.EXCEL),
        ExcelReportWriter(),
    )
    overview = load_workbook(io.BytesIO(next(iter(files.values()))))["Overview"]
    assert not overview._charts
    assert next(row for row in overview.values if row[0] == "Overall Match Rate")[1] == "N/A"


def test_cp1252_encoding_failure_and_safe_archive_name_rejections():
    from diffiq.infrastructure.reports.csv_report import _validate_names

    setup = csv_pair(b"value\n\xe7\x95\x8c\n", b"value\nsame\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    result = publish(setup)
    options = settings(S.RECORDS, format=ReportFormat.CSV, options=CsvOptions(encoding="cp1252"))
    failure = setup.exports.generate(ExportIntent(result.execution_id, options), CsvReportWriter())
    assert failure.failure is ExportFailure.WRITE_FAILED and "Choose UTF-8" in failure.message
    assert setup.exports.bundle() is None
    for names in (("../detail.csv",), ("A.csv", "a.csv"), ("/absolute.csv",), ("C:\\detail.csv",)):
        with pytest.raises(ExportRejected):
            _validate_names(names)


def test_real_writer_output_growth_and_candidate_cleanup(positional):
    setup, result = positional
    prior, files = generate(setup, result, settings(S.SUMMARY), JsonReportWriter())

    class SmallArchiveBudget(ExcelReportWriter):
        def estimate(self, preview):
            return replace(
                super().estimate(preview), artifact_bytes=1000, largest_artifact_bytes=1000
            )

    options = settings(S.CELLS, format=ReportFormat.EXCEL)
    failure = setup.exports.generate(
        ExportIntent(result.execution_id, options), SmallArchiveBudget()
    )
    assert failure.failure is ExportFailure.RESOURCE_LIMIT and failure.bundle is None
    assert setup.exports.bundle().generation_id == prior.generation_id
    (artifact,) = prior.artifacts
    assert setup.exports.download(prior.generation_id, artifact.id)[1] == files[artifact.name]
    replacement, _ = generate(setup, result, options, ExcelReportWriter())
    assert replacement.generation_id != prior.generation_id
    with pytest.raises(ExportRejected):
        setup.exports.download(prior.generation_id, artifact.id)
