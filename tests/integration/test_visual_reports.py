"""Independent adapter read-back for R14-AC-001, 003–004, 010–014 and 016–017."""

import io
import json
import re
from dataclasses import replace

import pytest
from pypdf import PdfReader
from test_comparison_probe import pinned_inputs
from test_comparison_setup import _session
from test_dataset_ingestion import MANUAL, select
from test_export_foundation import settings
from test_investigation_projections import publish
from test_reconciliation_preparation import csv_pair
from test_report_writers import generate

from diffiq.domain.acceptance_config import AcceptanceConfig, AcceptanceMode
from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.duplicates import PreparationErrorPolicy
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.sources import Side
from diffiq.infrastructure.reports.html_report import HtmlReportWriter
from diffiq.infrastructure.reports.pdf_report import PdfReportWriter
from diffiq.services.dataset_ingestion import AttemptStatus
from diffiq.services.export_service import ExportFailure, ExportLimits
from diffiq.services.export_settings import (
    ExportIntent,
    ExportSettings,
    PdfOptions,
    ReportFormat,
    ReportType,
    Scope,
    Values,
    applicable_sections,
    preset,
)
from diffiq.services.export_settings import (
    ReportSection as S,
)
from diffiq.services.investigation_pairs import PairQuery, PairView

HTML = HtmlReportWriter()
PDF = PdfReportWriter()


def html_payload(content):
    match = re.search(
        rb'<script type="application/json" id="report-data">(.*?)</script>', content, re.S
    )
    assert match is not None
    return json.loads(match[1])


def only_file(files):
    assert len(files) == 1
    return next(iter(files.values()))


def standard(mode, writer, kind, **kwargs):
    return ExportSettings(
        kind, writer.format, preset(kind, applicable_sections(mode, deduplication=False)), **kwargs
    )


def fixture(mode, source=b"id,value\n1,same\n2,old\n", target=b"id,value\n1,same\n2,new\n"):
    setup = csv_pair(source, target)
    setup.set_mode(mode)
    if mode is ComparisonMode.KEY_BASED:
        setup.set_keys(setup.mapping().suggestions[:1], invalid_policy=InvalidKeyPolicy.EXCLUDE)
    return setup, publish(setup)


@pytest.mark.parametrize("mode", list(ComparisonMode))
@pytest.mark.parametrize("kind", [ReportType.SUMMARY, ReportType.DETAILED, ReportType.DISCREPANCY])
def test_html_presets_preserve_execution_evidence(mode, kind):
    setup, result = fixture(mode)
    options = standard(mode, HTML, kind, values=Values.BOTH)
    bundle, files = generate(setup, result, options, HTML)
    report = html_payload(only_file(files))
    metadata = report["execution"]
    assert metadata["execution_id"] == str(result.execution_id)
    assert metadata["status"] == result.status
    assert metadata["verdict"] == result.summary.acceptance.verdict
    assert set(report["sections"]) == options.sections
    records = report["sections"][S.SUMMARY]["entries"][0]
    assert records["counts"]["exact_matches"] == 1
    assert records["overall_rate"]["value"] == pytest.approx(
        100 / 3 if mode is ComparisonMode.KEYLESS else 50
    )
    assert all(
        len(report["sections"][section]["entries"]) == selected
        and len(report["sections"][section].get("contributors", [])) == contributors
        for section, selected, contributors in bundle.preview.expected_counts()
    )
    if mode is ComparisonMode.KEYLESS:
        assert records["compared_pairs"]["status"] == "NOT_APPLICABLE"
        assert "value" not in records["compared_pairs"]
        assert S.CELLS not in report["sections"]


@pytest.mark.parametrize("mode", list(ComparisonMode))
def test_pdf_a4_summary_and_authoritative_verdict(mode):
    setup, result = fixture(mode)
    bundle, files = generate(setup, result, standard(mode, PDF, ReportType.SUMMARY), PDF)
    document = PdfReader(io.BytesIO(only_file(files)), strict=True)
    assert len(document.pages) > 1
    first = document.pages[0].extract_text()
    assert "DiffIQ Reconciliation Report" in first
    assert f"Acceptance verdict: {result.summary.acceptance.verdict}" in first
    assert f"Execution status: {result.status}" in first
    assert "Record outcome distribution" in first
    assert bundle.intent.execution_id == result.execution_id
    text = "".join(page.extract_text() for page in document.pages)
    assert "Column Statistics" in text and "Acceptance Evaluation" in text
    assert ("33.3333%" if mode is ComparisonMode.KEYLESS else "50%") in text
    assert "N/A (NOT_APPLICABLE)" in text if mode is ComparisonMode.KEYLESS else "50%" in text
    for number, page in enumerate(document.pages, 1):
        assert page.mediabox.width == pytest.approx(595.276, abs=0.01)
        assert page.mediabox.height == pytest.approx(841.89, abs=0.01)
        assert f"Page {number}" in page.extract_text().splitlines()
        assert "/Annots" not in page
    assert "/OpenAction" not in document.root_object


def test_pdf_long_tables_repeat_headers_and_escape_markup():
    # Mapped columns exercise pagination, long unbroken labels, and literal escaped text.
    columns = [
        ("Café & <link> " + "é" * 92) if index == 23 else f"Measure{index:02}"
        for index in range(24)
    ]
    content = (",".join(columns) + "\n" + ",".join("10" for _ in columns) + "\n").encode()
    setup, result = fixture(ComparisonMode.ROW_POSITION, content, content)
    option = settings(
        S.COLUMNS, S.SUMMARY, format=ReportFormat.PDF, options=PdfOptions(charts=False)
    )
    _, files = generate(setup, result, option, PDF)
    doc = PdfReader(io.BytesIO(only_file(files)), strict=True)
    pages = [page.extract_text() for page in doc.pages]
    text = "".join(pages)
    assert len(pages) > 5
    assert sum("Mapped columns" in page for page in pages) > 3
    assert "Café & <link>" in text and "Measure00" in text
    assert "Record outcome distribution" not in text
    assert "Applied Configuration" not in text
    invalid_settings = replace(option, sections=option.sections | {S.RECORDS})
    failure = setup.exports.generate(ExportIntent(result.execution_id, invalid_settings), PDF)
    assert failure.failure is ExportFailure.INVALID_REQUEST


def test_pdf_unsupported_font_has_actionable_failure():
    source = "id,東京\n1,2\n".encode()
    setup, result = fixture(ComparisonMode.ROW_POSITION, source, source)
    failure = setup.exports.generate(
        ExportIntent(result.execution_id, settings(S.COLUMNS, format=ReportFormat.PDF)), PDF
    )
    assert failure.failure is ExportFailure.WRITE_FAILED
    assert "Export HTML" in failure.message


def test_pdf_long_input_names_wrap_without_losing_filename_evidence():
    selection, ingestion, setup = _session()
    filenames = ("Résumé&" + "w" * 96 + ".csv", "Préparé" + "m" * 96 + ".csv")
    for side, filename in zip(Side, filenames, strict=True):
        select(selection, side, b"value\n42\n", name=filename)
        ingestion.set_draft(side, MANUAL)
        assert ingestion.ingest(side).status is AttemptStatus.SUCCEEDED
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.schema.refresh()
    setup.save_mapping(setup.mapping().suggestions[0])
    result = publish(setup)
    _, files = generate(setup, result, settings(S.DATASETS, format=ReportFormat.PDF), PDF)
    doc = PdfReader(io.BytesIO(only_file(files)), strict=True)
    text = "".join(page.extract_text() for page in doc.pages)
    for filename in filenames:
        assert filename in text.replace("\n", "").replace(" ", "")


def test_visual_header_only_preserves_undefined_and_strict_failure():
    mode = ComparisonMode.ROW_POSITION
    setup = csv_pair(b"id,value\n", b"id,value\n")
    setup.set_mode(mode)
    setup.stage_acceptance(AcceptanceConfig(AcceptanceMode.STRICT))
    setup.apply_acceptance()
    result = publish(setup)
    _, files = generate(setup, result, standard(mode, HTML, ReportType.SUMMARY), HTML)
    report = html_payload(only_file(files))
    assert report["execution"]["verdict"] == result.summary.acceptance.verdict == "FAIL"
    rate = report["sections"]["summary"]["entries"][0]["overall_rate"]
    assert rate["status"] == "UNDEFINED" and "value" not in rate
    _, files = generate(setup, result, standard(mode, PDF, ReportType.SUMMARY), PDF)
    first = PdfReader(io.BytesIO(only_file(files))).pages[0].extract_text()
    assert "N/A (UNDEFINED)" in first
    assert "Record outcome distribution" not in first


@pytest.mark.parametrize("limit", [None, 1, 100])
@pytest.mark.parametrize("representation", list(Values))
def test_html_full_scope_then_limits_with_original_traceability(limit, representation):
    source = ("id,value\n" + "".join(f"{i},original\n" for i in range(110))).encode()
    target = source.replace(b"original", b"prepared")
    setup, result = fixture(ComparisonMode.ROW_POSITION, source, target)
    opts = settings(S.SUMMARY, S.CELLS, format=ReportFormat.HTML, values=representation)
    opts = replace(
        opts,
        scope=Scope.FILTERED,
        filters=((S.CELLS, PairQuery(view=PairView.MISMATCHES)),),
        detail_limit=limit,
    )
    bundle, files = generate(setup, result, opts, HTML)
    report = html_payload(only_file(files))
    coverage = next(part["entries"] for part in report["coverage"] if part["section"] == S.CELLS)
    assert coverage["filtered"] == coverage["available"] == 110
    count = limit or 100
    assert coverage["excluded"] == 110 - count
    cells = report["sections"][S.CELLS]["entries"]
    assert coverage["selected"] == len(cells) == count
    for source in (cell["source"] for cell in cells):
        assert source["original"] == (None if representation is Values.PREPARED else "original")
        assert (source["prepared"] is None) is (representation is Values.ORIGINAL)
    assert all(cell["pair"]["source"]["reference"]["location"]["record"] for cell in cells)
    assert report["sections"][S.SUMMARY]["entries"][0]["compared_pairs"]["value"] == 110
    invalid = replace(opts, detail_limit=101)
    failure = setup.exports.generate(ExportIntent(result.execution_id, invalid), HTML)
    assert failure.failure is ExportFailure.INVALID_REQUEST
    assert setup.exports.download(bundle.generation_id, bundle.artifacts[0].id)[1] == only_file(
        files
    )


def test_html_keyless_nested_limits_and_stale_pinning():
    source = b"id,value\n" + b"1,repeated\n" * 120
    setup, result = fixture(ComparisonMode.KEYLESS, source, source)
    setup.set_mode(ComparisonMode.ROW_POSITION)
    opts = settings(S.GROUPS, S.SUMMARY, format=ReportFormat.HTML)
    _, files = generate(setup, result, opts, HTML)
    report = html_payload(only_file(files))
    assert "The selected result is stale." in report["execution"]["warnings"]
    assert report["execution"]["comparison_mode"] == ComparisonMode.KEYLESS
    group = report["sections"][S.GROUPS]
    assert len(group["entries"]) == 1
    contributors = group["contributors"]
    assert len(contributors) == 100
    assert {member["group_id"] for member in contributors} == {
        group["entries"][0]["group"]["group_id"]
    }
    assert group["entries"][0]["contributor_coverage"] == {
        "available": 240,
        "filtered": 240,
        "selected": 100,
        "excluded": 140,
    }
    assert report["sections"][S.SUMMARY]["entries"][0]["total_matches"] == 120


def test_html_adversarial_values_stay_in_inert_payload():
    attack = "</script><img src='https://example.invalid/' onerror='globalThis.executed=1'> & \"javascript:alert(1)\"\u2028\u2029"
    data = ('id,value\n1,"' + attack.replace('"', '""') + '"\n').encode()
    setup, result = fixture(ComparisonMode.ROW_POSITION, data, data)
    _, files = generate(setup, result, settings(S.RECORDS, format=ReportFormat.HTML), HTML)
    content = only_file(files)
    assert attack.encode() not in content
    assert b"\\u003c/script\\u003e" in content
    assert b"sha256-" in content and b"default-src 'none'" in content
    row = html_payload(content)["sections"][S.RECORDS]["entries"][0]
    assert row["source"]["values"][1]["original"] == attack


def test_html_preserves_pinned_temporal_values_and_typed_excel_errors():
    _, _, setup, _, _ = pinned_inputs()
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    result = publish(setup)
    opts = settings(S.ERROR_PAIR_CELLS, S.ERRORS, format=ReportFormat.HTML, values=Values.BOTH)
    _, files = generate(setup, result, opts, HTML)
    sections = html_payload(only_file(files))["sections"]
    amount, day = sections[S.ERROR_PAIR_CELLS]["entries"]
    assert amount["pair"]["pair_id"] == day["pair"]["pair_id"]
    assert amount["source_location"]["line_start"] == 5
    assert amount["target_location"]["cell"] == "A5"
    assert amount["target"]["original"] == {"$type": "excel_error", "value": "#N/A"}
    assert amount["target"]["reason"] == "EXCEL_CELL_ERROR"
    assert day["source"]["prepared_text"] == "2026-04-02"
    assert day["source"]["prepared"]["domain"] == "date"
    assert day["source"]["prepared"]["value"]["$type"] == "rational"
    assert len(sections[S.ERRORS]["entries"]) == 2


def test_visual_size_and_integrity_failures_preserve_previous_download(monkeypatch):
    setup, result = fixture(ComparisonMode.ROW_POSITION)
    opts = settings(S.RECORDS, format=ReportFormat.HTML)
    bundle, files = generate(setup, result, opts, HTML)
    preview = setup.exports.preview(ExportIntent(result.execution_id, opts))

    class AlteredMarkup(HtmlReportWriter):
        def validate(self, report, artifacts):
            ((artifact, content),) = artifacts
            super().validate(
                report, ((artifact, content.replace(b"<!doctype html>", b"<!DOCTYPE HTML>")),)
            )

    failure = setup.exports.generate(ExportIntent(result.execution_id, opts), AlteredMarkup())
    assert failure.failure is ExportFailure.INVALID_ARTIFACT
    limits = ExportLimits(artifact_bytes=256)
    monkeypatch.setattr(setup.exports, "_limits", limits)

    class AdmittedThenOversized(HtmlReportWriter):
        def estimate(self, preview):
            return replace(
                super().estimate(preview), largest_artifact_bytes=256, artifact_bytes=256
            )

    failure = setup.exports.generate(
        ExportIntent(result.execution_id, opts), AdmittedThenOversized()
    )
    assert failure.failure is ExportFailure.RESOURCE_LIMIT
    assert setup.exports.download(bundle.generation_id, bundle.artifacts[0].id)[1] == only_file(
        files
    )
    assert (
        setup.exports.preview(ExportIntent(result.execution_id, opts)).metadata == preview.metadata
    )
