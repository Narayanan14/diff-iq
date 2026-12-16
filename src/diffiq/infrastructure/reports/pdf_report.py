"""Paginated management summaries over the pinned export projection."""

import io
from collections.abc import Callable, Iterable, Iterator
from dataclasses import fields
from datetime import date, datetime, time
from decimal import Decimal
from fractions import Fraction
from itertools import batched, chain
from pathlib import Path
from typing import cast
from uuid import UUID
from xml.sax.saxutils import escape

import reportlab
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from reportlab.lib import colors, pagesizes
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Flowable, LongTable, Paragraph, SimpleDocTemplate, TableStyle

from diffiq.domain.acceptance import AcceptanceEvaluation
from diffiq.domain.result_metrics import ColumnMetrics, Metric, RecordMetrics
from diffiq.infrastructure.reports.encoding import (
    MIB,
    SequentialOutput,
    dump,
    identity,
    invalid,
    reserve,
    rows,
)
from diffiq.infrastructure.reports.tables import flatten, title
from diffiq.infrastructure.reports.visual_summary import (
    SECTION_TITLES,
    metric_label,
    outcome_counts,
)
from diffiq.services.export_projection import ReportDataset, ReportMetadata, ReportPreview
from diffiq.services.export_service import (
    Artifact,
    ArtifactSink,
    ExportFailure,
    ExportRejected,
    ReportInput,
    WriterEstimate,
)
from diffiq.services.export_settings import PdfOptions, ReportFormat, ReportSection

INK = colors.HexColor("#152940")
MUTED = colors.HexColor("#425A70")
TEAL = colors.HexColor("#087969")
DIVIDER = colors.HexColor("#D5E0E8")
PAPER = colors.HexColor("#F2F6F9")
MARGIN = 42
FONT = "DiffIQ Vera"
BOLD = "DiffIQ Vera Bold"
REPORT_TITLE = "DiffIQ Reconciliation Report"


def _page_size(report: ReportInput) -> tuple[float, float]:
    options = report.preview.metadata.settings.options
    if isinstance(options, PdfOptions) and options.landscape:
        return pagesizes.landscape(pagesizes.A4)
    return pagesizes.A4


def _font(name: str, file: str) -> None:
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, str(Path(reportlab.__file__).parent / "fonts" / file)))


def _display(value: object) -> str:
    if isinstance(value, Metric):
        label = metric_label(value)
        if value.reason:
            return f"{label}. {value.reason}"
        if value.denominator is not None:
            return f"{label} [{value.numerator:,} / {value.denominator:,}]"
        return label
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (str, Decimal, Fraction, UUID)):
        return str(value)
    if value is None:
        return "None"
    return dump(value)


def _fields(value: object) -> Iterator[tuple[str, str]]:
    for field in flatten(value):
        path = str(field["Field"])
        label = " / ".join(title(part) for part in path.split("."))
        yield label, _display(field["Value"])


class _OutcomeChart(Flowable):
    def __init__(self, counts: tuple[tuple[str, int], ...], width: float) -> None:
        super().__init__()
        self.counts = counts
        self.width = min(width, 460)
        self.height = 34 + 19 * len(counts)

    def draw(self) -> None:
        canvas = self.canv
        canvas.setFillColor(PAPER)
        canvas.roundRect(0, 0, self.width, self.height, 8, fill=1, stroke=0)
        canvas.setFillColor(INK)
        canvas.setFont(BOLD, 10)
        canvas.drawString(12, self.height - 18, "Record outcome distribution")
        canvas.setFont(FONT, 9)
        maximum = max(value for _, value in self.counts)
        for index, (label, count) in enumerate(self.counts):
            y = self.height - 38 - 19 * index
            canvas.setFillColor(INK)
            canvas.drawString(12, y, label)
            canvas.drawRightString(self.width - 12, y, f"{count:,}")
            if count:
                canvas.setFillColor(TEAL)
                canvas.rect(145, y - 1, (self.width - 228) * count / maximum, 9, fill=1, stroke=0)


class _Layout:
    def __init__(self, report: ReportInput, meter: Callable[[int], None]) -> None:
        _font(FONT, "Vera.ttf")
        _font(BOLD, "VeraBd.ttf")
        self.report = report
        self.meter = meter
        self.width = _page_size(report)[0] - 2 * MARGIN - 12
        self.story: list[Flowable] = []
        self.working = 8 * MIB

    def paragraph(
        self,
        text: str,
        *,
        size: int = 9,
        bold: bool = False,
        color: colors.Color = INK,
        heading: bool = False,
    ) -> Paragraph:
        font = BOLD if bold else FONT
        # Do not allow the library to substitute missing glyphs silently.
        glyphs = cast(TTFont, pdfmetrics.getFont(font)).face.charWidths
        if not all(ord(char) in glyphs or char in "\r\n\t" for char in text):
            raise ExportRejected(
                ExportFailure.WRITE_FAILED,
                "The PDF font cannot display some report characters. Export HTML for this text.",
            )
        self.working += 2400 + len(text) * 20
        self.meter(self.working)
        safe = escape(text).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br/>")
        style = ParagraphStyle(
            "Report",
            fontName=font,
            fontSize=size,
            leading=size + 4,
            textColor=color,
            splitLongWords=True,
            keepWithNext=heading,
            spaceBefore=12 if heading else 0,
            spaceAfter=5 if heading else 0,
        )
        return Paragraph(safe, style)

    def heading(self, text: str) -> None:
        self.story.append(self.paragraph(text, size=14, bold=True, heading=True))

    def table(
        self, header: tuple[str, ...], data: Iterable[tuple[str, ...]], widths: tuple[float, ...]
    ) -> None:
        cells = [[self.paragraph(value, bold=True, color=colors.white) for value in header]]
        for row in data:
            cells.append([self.paragraph(value) for value in row])
        self.story.append(
            LongTable(
                cells,
                colWidths=[width * self.width for width in widths],
                repeatRows=1,
                splitInRow=1,
                hAlign="LEFT",
                style=TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), INK),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("TOPPADDING", (0, 1), (-1, -1), 2),
                        ("BOTTOMPADDING", (0, 1), (-1, -1), 2),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PAPER]),
                        ("LINEBELOW", (0, -1), (-1, -1), 0.4, DIVIDER),
                    ]
                ),
            )
        )

    def fields(self, fields: Iterable[tuple[str, str]]) -> None:
        self.table(("Field", "Value"), fields, (0.44, 0.56))

    def opening(self) -> None:
        metadata = self.report.preview.metadata
        verdict_color = {"PASS": TEAL, "FAIL": colors.HexColor("#A2243A")}.get(
            metadata.verdict, MUTED
        )
        self.story.extend(
            (
                self.paragraph(REPORT_TITLE, size=24, bold=True),
                self.paragraph(f"{title(metadata.report_type)} report", size=11, color=MUTED),
                self.paragraph(
                    f"Acceptance verdict: {metadata.verdict}",
                    size=17,
                    bold=True,
                    color=verdict_color,
                ),
                self.paragraph(
                    f"Execution status: {metadata.status}   |   "
                    f"Comparison: {title(metadata.comparison_mode)}   |   "
                    f"Schema: {title(metadata.schema_policy)}",
                    size=10,
                ),
                self.paragraph("This report may contain sensitive dataset data.", color=MUTED),
            )
        )
        for warning in metadata.warnings:
            self.story.append(self.paragraph(warning, bold=True, color=verdict_color))

    def summary(self, metrics: RecordMetrics) -> None:
        self.table(
            ("Overall match rate", "Total matches", "Comparison units"),
            [
                (
                    metric_label(metrics.overall_rate),
                    str(metrics.total_matches),
                    str(metrics.overall_units),
                )
            ],
            (0.42, 0.29, 0.29),
        )
        counts = outcome_counts(metrics)
        options = self.report.preview.metadata.settings.options
        if (not isinstance(options, PdfOptions) or options.charts) and any(
            value for _, value in counts
        ):
            self.story.append(_OutcomeChart(counts, self.width))
        source, target = metrics.counts.source, metrics.counts.target
        self.table(
            ("Original record populations", "Source", "Target"),
            (
                (
                    title(field.name),
                    str(getattr(source, field.name)),
                    str(getattr(target, field.name)),
                )
                for field in fields(source)
                if field.name != "outcomes"
            ),
            (0.54, 0.23, 0.23),
        )
        source_outcomes, target_outcomes = dict(source.outcomes), dict(target.outcomes)
        self.table(
            ("Primary disposition", "Source", "Target"),
            (
                (
                    title(outcome.value),
                    _display(source_outcomes.get(outcome)),
                    _display(target_outcomes.get(outcome)),
                )
                for outcome in dict.fromkeys((*source_outcomes, *target_outcomes))
            ),
            (0.54, 0.23, 0.23),
        )
        self.fields(
            _fields(
                {
                    **{
                        field.name: getattr(metrics, field.name)
                        for field in fields(metrics)
                        if field.name != "counts"
                    },
                    "overall_unmatched_rate": metrics.overall_unmatched_rate,
                    "exact_matches": metrics.counts.exact_matches,
                    "rule_matches": metrics.counts.rule_matches,
                    "source_only": metrics.counts.source_only,
                    "target_only": metrics.counts.target_only,
                }
            )
        )

    def execution(self, metadata: ReportMetadata) -> None:
        export_settings = "\n".join(
            "  |  ".join(f"{label} = {value}" for label, value in line)
            for line in batched(_fields(metadata.settings), 3)
        )
        self.fields(
            chain(
                _fields(
                    {
                        **identity(self.report),
                        **{
                            field.name: getattr(metadata, field.name)
                            for field in fields(metadata)
                            if field.name not in ("datasets", "settings")
                        },
                    },
                ),
                [("Export settings", export_settings)],
            )
        )
        self.datasets(metadata.datasets)

    def datasets(self, datasets: tuple[ReportDataset, ...]) -> None:
        source, target = datasets
        self.table(
            ("Input dataset", "Source", "Target"),
            (
                (
                    title(field.name),
                    _display(getattr(source, field.name)),
                    _display(getattr(target, field.name)),
                )
                for field in fields(source)
                if field.name != "side"
            ),
            (0.2, 0.4, 0.4),
        )

    def acceptance(self, evaluation: AcceptanceEvaluation) -> None:
        self.story.append(self.paragraph(evaluation.reason, bold=True))
        if evaluation.criteria:
            self.table(
                ("Criterion", "Expected", "Actual", "Outcome and reason"),
                (
                    (
                        item.criterion.value,
                        _display(item.expected),
                        _display(item.actual),
                        f"{item.outcome}\n{item.reason}",
                    )
                    for item in evaluation.criteria
                ),
                (0.28, 0.14, 0.23, 0.35),
            )
        self.fields(_fields(evaluation.settings))

    def columns(self, columns: tuple[ColumnMetrics, ...]) -> None:
        if not columns:
            self.story.append(self.paragraph("There are no evaluated columns."))
            return

        def entries() -> Iterator[tuple[str, str, str]]:
            for item in columns:
                mapping = "\n".join(
                    f"{side}: {binding.label} [{binding.position}]\n"
                    f"{binding.internal_id} / {binding.version}"
                    for side, binding in (
                        ("Source", item.mapping.source),
                        ("Target", item.mapping.target),
                    )
                )
                rates = "\n".join(
                    (f"Evaluated: {item.evaluated}",)
                    + tuple(
                        f"{name}: {count} / {metric_label(rate)}"
                        + (f"\n{rate.reason}" if rate.reason else "")
                        for name, count, rate in (
                            ("Matches", item.matches, item.match_rate),
                            ("Mismatches", item.mismatches, item.mismatch_rate),
                            ("Errors", item.errors, item.error_rate),
                        )
                    )
                )
                by_outcome = dict(item.outcome_rates)
                outcomes = "\n".join(
                    f"{title(outcome.value)}: {count} / {metric_label(by_outcome[outcome])}"
                    for outcome, count in item.outcomes
                )
                yield mapping, rates, outcomes

        self.table(
            ("Mapped columns", "Counts and rates", "Cell outcome distribution"),
            entries(),
            (0.34, 0.26, 0.4),
        )

    def coverage(self) -> None:
        self.heading("Export Scope and Coverage")
        scope = title(self.report.preview.metadata.settings.scope)
        self.story.append(
            self.paragraph(f"{scope} results. Reconciliation metrics use the full execution.")
        )
        self.table(
            ("Section", "Available", "Filtered", "Included", "Excluded"),
            (
                (
                    SECTION_TITLES[item.section],
                    str(item.entries.available),
                    str(item.entries.filtered),
                    str(item.entries.selected),
                    str(item.entries.excluded),
                )
                for item in self.report.preview.sections
            ),
            (0.36, 0.16, 0.16, 0.16, 0.16),
        )
        self.story.append(
            self.paragraph("Detail coverage rates are N/A for summary-level sections.", color=MUTED)
        )

    def page(self, canvas: Canvas, document: SimpleDocTemplate) -> None:
        self.report.checkpoint()
        width, height = document.pagesize
        canvas.setTitle(REPORT_TITLE)
        canvas.setAuthor("DiffIQ")
        canvas.setFillColor(MUTED)
        canvas.setStrokeColor(DIVIDER)
        canvas.setFont(FONT, 9)
        canvas.drawString(MARGIN, height - 33, "DiffIQ  /  Reconciliation")
        canvas.line(MARGIN, height - 40, width - MARGIN, height - 40)
        canvas.line(MARGIN, 39, width - MARGIN, 39)
        canvas.drawString(MARGIN, 24, "Sensitive dataset information")
        canvas.drawRightString(width - MARGIN, 24, f"Page {document.page}")


class PdfReportWriter:
    format = ReportFormat.PDF

    def estimate(self, preview: ReportPreview) -> WriterEstimate:
        return reserve(1, working=56 * MIB)

    def write(
        self, report: ReportInput, sink: ArtifactSink
    ) -> tuple[tuple[ReportSection, int, int], ...]:
        layout = _Layout(report, sink.check_working_bytes)
        layout.opening()
        counts = []
        for item in report.preview.sections:
            layout.heading(SECTION_TITLES[item.section])
            count = 0
            for count, entry in enumerate(rows(report, item.section), 1):
                if isinstance(entry, RecordMetrics):
                    layout.summary(entry)
                elif isinstance(entry, AcceptanceEvaluation):
                    layout.acceptance(entry)
                elif isinstance(entry, ReportMetadata):
                    layout.execution(entry)
                elif item.section is ReportSection.DATASETS:
                    layout.datasets(cast(tuple[ReportDataset, ...], entry))
                elif item.section is ReportSection.COLUMNS and isinstance(entry, tuple):
                    layout.columns(entry)
                else:
                    layout.fields(_fields(entry))
            counts.append((item.section, count, 0))
        layout.coverage()
        with (
            sink.file(report.filename) as emit,
            io.BufferedWriter(SequentialOutput(emit)) as output,
        ):
            document = SimpleDocTemplate(
                output,
                pagesize=_page_size(report),
                leftMargin=MARGIN,
                rightMargin=MARGIN,
                topMargin=49,
                bottomMargin=47,
                pageCompression=1,
            )
            document.build(layout.story, onFirstPage=layout.page, onLaterPages=layout.page)
        return tuple(counts)

    def validate(self, report: ReportInput, artifacts: tuple[tuple[Artifact, bytes], ...]) -> None:
        if len(artifacts) != 1 or artifacts[0][0].name != report.filename:
            raise invalid()
        try:
            self._validate_pdf(report, PdfReader(io.BytesIO(artifacts[0][1]), strict=True))
        except PdfReadError:
            raise invalid() from None

    def _validate_pdf(self, report: ReportInput, reader: PdfReader) -> None:
        root = reader.root_object
        if (
            reader.is_encrypted
            or not len(reader.pages)
            or any(
                key in root for key in ("/OpenAction", "/AA", "/Names", "/AcroForm", "/AF", "/URI")
            )
        ):
            raise invalid()
        width, height = _page_size(report)
        metadata = report.preview.metadata
        expected = {
            f"Acceptance verdict: {metadata.verdict}",
            f"Execution status: {metadata.status}",
            str(metadata.execution_id),
            "Export Scope and Coverage",
            *(SECTION_TITLES[item.section] for item in report.preview.sections),
        }
        if any(item.section is ReportSection.SUMMARY for item in report.preview.sections):
            (metrics,) = rows(report, ReportSection.SUMMARY)
            if not isinstance(metrics, RecordMetrics):
                raise invalid()
            expected.add(metric_label(metrics.overall_rate).split(" (exact:")[0])
        for index, page in enumerate(reader.pages, 1):
            report.checkpoint()
            if (
                abs(float(page.mediabox.width) - width) > 0.01
                or abs(float(page.mediabox.height) - height) > 0.01
                or any(key in page for key in ("/AA", "/Annots", "/AF"))
            ):
                raise invalid()
            text = page.extract_text()
            if f"Page {index}" not in text.splitlines() or "DiffIQ  /  Reconciliation" not in text:
                raise invalid()
            if index == 1 and any(
                label not in text
                for label in (
                    REPORT_TITLE,
                    f"Acceptance verdict: {metadata.verdict}",
                    f"Execution status: {metadata.status}",
                )
            ):
                raise invalid()
            expected = {value for value in expected if value not in text}
        if expected:
            raise invalid()
