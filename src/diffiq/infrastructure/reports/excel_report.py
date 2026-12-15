"""Memory-bounded multi-sheet workbook generation and package validation."""

import io
import math
import re
from collections.abc import Iterable
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from tempfile import TemporaryDirectory
from typing import Any
from uuid import UUID
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from xlsxwriter import Workbook  # type: ignore[import-untyped]
from xlsxwriter.worksheet import Worksheet  # type: ignore[import-untyped]

from diffiq.domain.result_metrics import Metric, RecordMetrics
from diffiq.infrastructure.reports.encoding import (
    MIB,
    SequentialOutput,
    dump,
    identity,
    invalid,
    reserve,
    rows,
)
from diffiq.infrastructure.reports.tables import METRIC_HEADERS, DetailTable, Row, flatten, title
from diffiq.services.export_projection import ReportPreview
from diffiq.services.export_service import (
    Artifact,
    ArtifactSink,
    ExportFailure,
    ExportRejected,
    ReportInput,
    WriterEstimate,
)
from diffiq.services.export_settings import DETAIL, ExcelOptions, ReportFormat, ReportSection

MAX_ROWS = 1_048_576
MAX_COLUMNS = 16_384
MAX_TEXT = 32_767
MAX_SHEETS = 64
WORKING = 48 * MIB
_XML = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_SHEETS = {
    ReportSection.SUMMARY: "Reconciliation Summary",
    ReportSection.DATASETS: "Dataset Summary",
    ReportSection.SCHEMA: "Schema Analysis",
    ReportSection.COLUMNS: "Column Statistics",
    ReportSection.ACCEPTANCE: "Acceptance Evaluation",
    ReportSection.QUALITY: "Data Quality Summary",
    ReportSection.EXECUTION: "Execution Details",
    ReportSection.RECORDS: "Evaluated Records",
    ReportSection.MISMATCHES: "Mismatched Records",
    ReportSection.CELLS: "Mismatched Cells",
    ReportSection.ERROR_PAIR_CELLS: "Retained Error Pair Cells",
    ReportSection.EVALUATED_CELLS: "Evaluated Cells",
    ReportSection.SOURCE_ONLY: "Source Only",
    ReportSection.TARGET_ONLY: "Target Only",
    ReportSection.INVALID_KEYS: "Invalid Keys",
    ReportSection.DUPLICATES: "Duplicate Issues",
    ReportSection.ERRORS: "Conversion Errors",
    ReportSection.DEDUPLICATION: "Deduplication Audit",
    ReportSection.RULE_MATCHES: "Rule-Based Matches",
    ReportSection.TRACEABILITY: "Record Traceability",
    ReportSection.CONFIGURATION: "Applied Configuration",
    ReportSection.GROUPS: "Keyless Groups",
    ReportSection.SURPLUS_GROUPS: "Keyless Surplus Groups",
}
_CONTRIBUTORS = {
    ReportSection.DUPLICATES: "Duplicate Contributors",
    ReportSection.GROUPS: "Keyless Contributors",
    ReportSection.SURPLUS_GROUPS: "Surplus Contributors",
    ReportSection.RULE_MATCHES: "Rule Match Contributors",
}
_COVERAGE = (
    "Section",
    "Unit",
    "Available",
    "Filtered",
    "Selected",
    "Excluded",
    "Detail Limit",
    "Coverage",
    "Coverage Status",
    "Reason",
    "Query",
    "Worksheet",
    "Worksheet Rows",
)
_FORMULA_REL = re.compile(r'TargetMode\s*=\s*["\x27]External["\x27]', re.IGNORECASE)


def _constraint(message: str) -> ExportRejected:
    return ExportRejected(ExportFailure.INVALID_REQUEST, message + " Select CSV or JSON instead.")


def _percent_places(number: float) -> int:
    for places in range(1, 9):
        if (not number or round(number, places) != 0) and (
            number == 100 or round(number, places) != 100
        ):
            return places
    return 9


def _number(value: Decimal | Fraction | int) -> int | float | str:
    if isinstance(value, int):
        return value if abs(value) < 10**15 else str(value)
    try:
        result = float(value)
    except OverflowError:
        return str(value)
    # Excel round-trips at most 15 significant decimal digits. Use text for
    # exact fractions or decimals outside that window, including underflow.
    if math.isfinite(result) and (result == 0 or abs(result) >= 2.2250738585072014e-308):
        lexical = format(result, ".15g")
        if Fraction(lexical) == Fraction(value):
            return float(lexical)
    return str(value)


def _inline(value: object) -> object:
    if value is None:
        return r"\N"
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, str):
        return r"\E" if value == "" else "\\" + value if value.startswith("\\") else value
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, Decimal, Fraction)):
        return _number(value)
    if isinstance(value, float) and math.isfinite(value):
        return value
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, dict) and "$type" in value and set(value) == {"$type", "value"}:
        return dump(value)
    return dump(value)


class _Workbook:
    def __init__(self, book: Workbook, sink: ArtifactSink) -> None:
        self.book = book
        self.sink = sink
        self.xml_bytes = 0
        self.sheet_start_bytes = 0
        self.largest_sheet_bytes = 0
        self.sheet_counts: dict[str, int] = {}
        self.header = book.add_format(
            {
                "bold": True,
                "font_color": "#FFFFFF",
                "bg_color": "#16334A",
                "text_wrap": True,
            }
        )
        self.warning = book.add_format({"bg_color": "#FFF3D6", "font_color": "#664900"})
        self.good = book.add_format({"bg_color": "#E3F2EB", "font_color": "#175943"})
        self.bad = book.add_format({"bg_color": "#FCECE8", "font_color": "#872D27"})
        self.rate_formats = {
            places: book.add_format({"num_format": "0." + "0" * places + '"%"'})
            for places in range(1, 10)
        }

    def _cell(self, sheet: Worksheet, row: int, col: int, value: object, style: Any) -> None:
        if isinstance(value, Metric):
            if value.value is None:
                value = "N/A"
            elif value.denominator is not None:
                value = float(value.value)
                style = self.rate_formats[_percent_places(value)]
            else:
                value = value.value
        value = _inline(value)
        self.xml_bytes += 66
        if isinstance(value, str):
            if len(value.encode("utf-16-le")) // 2 > MAX_TEXT:
                raise _constraint("A value exceeds the Excel cell text limit.")
            self.xml_bytes += len(value.encode("utf-8")) + 7 * (
                sum(value.count(mark) for mark in ("&", "<", ">", "\r", "_x"))
                + sum(ord(char) < 32 and char not in "\t\n\r" for char in value)
            )
            status = sheet.write_string(row, col, value, style)
        else:
            status = sheet.write(row, col, value, style)
        if status:
            raise _constraint("A cell exceeds Excel worksheet constraints.")

    def table(self, base: str, headers: tuple[str, ...], entries: Iterable[Row]) -> int:
        if not 1 <= len(headers) <= MAX_COLUMNS or len(set(headers)) != len(headers):
            raise _constraint("The selected columns exceed Excel width or naming constraints.")
        count = 0
        rows_in_sheet = 0
        index = 0
        sheet: Worksheet | None = None

        def start() -> Worksheet:
            nonlocal index
            index += 1
            name = _sheet_name(base, index)
            if len(self.sheet_counts) >= MAX_SHEETS:
                raise _constraint("The report exceeds the workbook worksheet budget.")
            self.sheet_counts[name] = 0
            self.sheet_start_bytes = self.xml_bytes
            page = self.book.add_worksheet(name)
            page.freeze_panes(1, 0)
            page.set_row(0, 28)
            for col, label in enumerate(headers):
                page.set_column(col, col, max(14, min(34, len(label) + 3)))
                self._cell(page, 0, col, label, self.header)
            return page

        def finish(page: Worksheet) -> None:
            self.sheet_counts[page.name] = rows_in_sheet
            page.autofilter(0, 0, rows_in_sheet, len(headers) - 1)
            self.largest_sheet_bytes = max(
                self.largest_sheet_bytes, self.xml_bytes - self.sheet_start_bytes
            )

        for entry in entries:
            self.sink.checkpoint()
            if sheet is None or rows_in_sheet >= MAX_ROWS - 1:
                if sheet is not None:
                    finish(sheet)
                rows_in_sheet = 0
                sheet = start()
            rows_in_sheet += 1
            count += 1
            for col, label in enumerate(headers):
                if label not in entry:
                    continue
                value = entry[label]
                style = None
                if label == "Outcome" and isinstance(value, str):
                    style = self.good if "MATCH" in value and "MISMATCH" not in value else self.bad
                elif label == "Field" and value == "Warning":
                    style = self.warning
                self._cell(sheet, rows_in_sheet, col, value, style)
            # XlsxWriter replaces the row staging file as it assembles each worksheet.
            # The current worksheet can briefly exist in both representations.
            self.sink.check_working_bytes(
                self.xml_bytes
                + max(self.largest_sheet_bytes, self.xml_bytes - self.sheet_start_bytes)
                + MIB
            )
        if sheet is None:
            sheet = start()
        finish(sheet)
        self.sink.check_working_bytes(self.xml_bytes + self.largest_sheet_bytes + MIB)
        return count


def _sheet_name(base: str, index: int) -> str:
    suffix = f" {index}" if index > 1 else ""
    return base[: 31 - len(suffix)] + suffix


def _pages(base: str, count: int) -> dict[str, int]:
    capacity = MAX_ROWS - 1
    return {
        _sheet_name(base, i + 1): max(0, min(capacity, count - i * capacity))
        for i in range(max(1, (count + capacity - 1) // capacity))
    }


def _overview(report: ReportInput, metrics: RecordMetrics | None) -> Iterable[Row]:
    meta = report.preview.metadata
    values = [
        ("Report Type", meta.report_type),
        ("Comparison Mode", meta.comparison_mode),
        ("Export Scope", meta.settings.scope),
        ("Execution Status", meta.status),
        ("Acceptance Verdict", meta.verdict),
        ("Execution ID", meta.execution_id),
        ("Executed At", meta.executed_at),
        ("Exported At", report.generated_at),
    ]
    values.extend(("Warning", warning) for warning in meta.warnings)
    values.extend(
        (
            f"{dataset.side.value.title()} Dataset",
            f"{dataset.filename} · {dataset.rows:,} × {dataset.columns:,}",
        )
        for dataset in meta.datasets
    )
    if metrics is not None:
        values.extend(
            (
                ("Overall Match Rate", metrics.overall_rate),
                ("Paired Match Rate", metrics.paired_rate),
                ("Overall Unmatched Rate", metrics.overall_unmatched_rate),
            )
        )
        values.extend(_distribution(metrics))
    for label, value in values:
        entry: Row = {"Field": label, "Value": value}
        if isinstance(value, Metric):
            entry.update(Status=value.state, Reason=value.reason, Exact=value.value)
        yield entry
    if ReportSection.QUALITY in meta.settings.sections:
        for value in rows(report, ReportSection.QUALITY):
            yield from flatten(value, "data_quality")
    for part in report.preview.sections:
        if part.entries.detail:
            yield {
                "Field": title(part.section),
                "Value": part.entries.percentage,
                "Status": part.entries.percentage.state,
                "Reason": part.entries.percentage.reason,
                "Numerator": part.entries.selected,
                "Denominator": part.entries.filtered,
            }


def _distribution(metrics: RecordMetrics) -> list[tuple[str, int]]:
    counts = metrics.counts
    return [
        ("Exact Matches", counts.exact_matches),
        ("Rule-Based Matches", counts.rule_matches),
        *(
            (label, n)
            for label, n in (
                ("Mismatches", counts.mismatch_pairs),
                ("Retained Error Pairs", counts.conversion_error_pairs),
            )
            if n is not None
        ),
        ("Source Only", counts.source_only),
        ("Target Only", counts.target_only),
    ]


class ExcelReportWriter:
    format = ReportFormat.EXCEL

    def estimate(self, preview: ReportPreview) -> WriterEstimate:
        return reserve(1, working=WORKING)

    def write(
        self, report: ReportInput, sink: ArtifactSink
    ) -> tuple[tuple[ReportSection, int, int], ...]:
        with (
            TemporaryDirectory(prefix="diffiq-report-") as scratch,
            sink.file(report.filename) as emit,
        ):
            with Workbook(
                SequentialOutput(emit),
                {
                    "constant_memory": True,
                    "tmpdir": scratch,
                    "strings_to_formulas": False,
                    "strings_to_urls": False,
                    "strings_to_numbers": False,
                },
            ) as book:
                writer = _Workbook(book, sink)
                counts = self._write_workbook(report, writer)
        return counts

    def _write_workbook(
        self, report: ReportInput, writer: _Workbook
    ) -> tuple[tuple[ReportSection, int, int], ...]:
        settings = report.preview.metadata.settings
        metrics = self._metrics(report)
        writer.table("Overview", METRIC_HEADERS, _overview(report, metrics))
        options = settings.options
        if (
            metrics is not None
            and metrics.overall_units
            and (not isinstance(options, ExcelOptions) or options.charts)
            and writer.sheet_counts["Overview"] > 11 + len(report.preview.metadata.warnings)
        ):
            # All categories and counts come from the stored result. Explicit cache
            # values support chart readers when row data has already been flushed.
            distribution = _distribution(metrics)
            first = 14 + len(report.preview.metadata.warnings)
            last = first + len(distribution) - 1
            if last <= writer.sheet_counts["Overview"]:
                chart = writer.book.add_chart({"type": "column"})
                chart.add_series(
                    {
                        "name": "Reconciliation outcomes",
                        "categories": ["Overview", first, 0, last, 0],
                        "values": ["Overview", first, 1, last, 1],
                        "categories_data": [label for label, _ in distribution],
                        "values_data": [value for _, value in distribution],
                        "fill": {"color": "#297F8C"},
                    }
                )
                chart.set_legend({"none": True})
                chart.set_title({"name": "Reconciliation outcomes"})
                writer.book.get_worksheet_by_name("Overview").insert_chart("I2", chart)
        counts = []
        coverage_rows: list[Row] = []
        for item in report.preview.sections:
            section = item.section
            name = _SHEETS[section]
            members = 0
            if section not in DETAIL:
                metadata = identity(report) if section is ReportSection.EXECUTION else {}
                writer.table(
                    name,
                    METRIC_HEADERS,
                    (
                        field
                        for value in (*rows(report, section), metadata)
                        if value
                        for field in flatten(value)
                    ),
                )
                written = 1
            else:
                table = DetailTable(report, section, grouped=item.contributors is not None)
                groups = {gid: (a, f, s) for gid, a, f, s in item.group_counts}
                written = writer.table(
                    name,
                    table.headers,
                    (table.row(value, report, groups) for value in rows(report, section)),
                )
                if item.contributors is not None:
                    members = writer.table(
                        _CONTRIBUTORS[section],
                        table.headers,
                        (
                            table.row(value, report, groups)
                            for value in rows(report, section, contributors=True)
                        ),
                    )
            counts.append((section, written, members))
            for unit, coverage, base in (
                ("Entries", item.entries, name),
                ("Contributors", item.contributors, _CONTRIBUTORS.get(section, "")),
            ):
                if coverage is not None:
                    for sheet, size in _pages(base, self._count_base(writer, base)).items():
                        coverage_rows.append(
                            dict(
                                zip(
                                    _COVERAGE,
                                    (
                                        section,
                                        unit,
                                        coverage.available,
                                        coverage.filtered,
                                        coverage.selected,
                                        coverage.excluded,
                                        coverage.limit,
                                        coverage.percentage,
                                        coverage.percentage.state,
                                        coverage.percentage.reason,
                                        item.query,
                                        sheet,
                                        size,
                                    ),
                                    strict=True,
                                )
                            )
                        )
        writer.table("Export Coverage", _COVERAGE, coverage_rows)
        return tuple(counts)

    @staticmethod
    def _count_base(writer: _Workbook, base: str) -> int:
        return sum(
            writer.sheet_counts[page]
            for index in range(1, MAX_SHEETS + 1)
            if (page := _sheet_name(base, index)) in writer.sheet_counts
        )

    @staticmethod
    def _metrics(report: ReportInput) -> RecordMetrics | None:
        if ReportSection.SUMMARY in report.preview.metadata.settings.sections:
            item = next(rows(report, ReportSection.SUMMARY))
            if isinstance(item, RecordMetrics):
                return item
        return None

    def validate(self, report: ReportInput, artifacts: tuple[tuple[Artifact, bytes], ...]) -> None:
        if len(artifacts) != 1 or artifacts[0][0].name != report.filename:
            raise invalid()
        expected = _pages("Overview", sum(1 for _ in _overview(report, self._metrics(report))))
        coverage_count = 0
        for item in report.preview.sections:
            count = item.entries.selected
            if item.section not in DETAIL:
                count = sum(
                    1 for value in rows(report, item.section) if value for _ in flatten(value)
                )
                if item.section is ReportSection.EXECUTION:
                    count += len(identity(report))
            pages = _pages(_SHEETS[item.section], count)
            if item.contributors is not None:
                pages.update(_pages(_CONTRIBUTORS[item.section], item.contributors.selected))
            coverage_count += len(pages)
            expected.update(pages)
        expected.update(_pages("Export Coverage", coverage_count))
        try:
            with ZipFile(io.BytesIO(artifacts[0][1])) as package:
                names = package.namelist()
                if len(names) != len(set(names)) or any("externalLinks/" in name for name in names):
                    raise invalid()
                for name in names:
                    report.checkpoint()
                    if name.endswith(".rels") and _FORMULA_REL.search(package.read(name).decode()):
                        raise invalid()
                root = ET.fromstring(package.read("xl/workbook.xml"))
                actual = [item.attrib["name"] for item in root.findall(f"{_XML}sheets/{_XML}sheet")]
                if actual != list(expected) or any(len(name) > 31 for name in actual):
                    raise invalid()
                for index, name in enumerate(actual, 1):
                    with package.open(f"xl/worksheets/sheet{index}.xml") as document:
                        self._validate_sheet(report, document, expected[name])
        except (ValueError, BadZipFile, KeyError, ET.ParseError) as exc:
            if isinstance(exc, ExportRejected):
                raise
            raise invalid() from None

    @staticmethod
    def _validate_sheet(report: ReportInput, document: Any, count: int) -> None:
        observed = 0
        data = None
        for event, element in ET.iterparse(document, events=("start", "end")):
            if element.tag in (f"{_XML}f", f"{_XML}hyperlinks"):
                raise invalid()
            if event == "start" and element.tag == f"{_XML}sheetData":
                data = element
            if event == "end" and element.tag == f"{_XML}row":
                observed += 1
                if observed % 64 == 0:
                    report.checkpoint()
                if element.get("r") != str(observed) or data is None:
                    raise invalid()
                data.remove(element)
        if observed != count + 1:
            raise invalid()
