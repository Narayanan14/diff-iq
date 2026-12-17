"""Immutable report settings shared by application entry points and writers."""

import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.mapping import ColumnBinding
from diffiq.services.investigation_originals import (
    DiagnosticQuery,
    DuplicateQuery,
    OccurrenceQuery,
    OriginalQuery,
)
from diffiq.services.investigation_pairs import PairQuery


class ReportType(StrEnum):
    SUMMARY = "summary"
    DETAILED = "detailed"
    DISCREPANCY = "discrepancy"
    CUSTOM = "custom"


class ReportFormat(StrEnum):
    EXCEL = "xlsx"
    CSV = "csv"
    JSON = "json"
    PDF = "pdf"
    HTML = "html"


class ReportSection(StrEnum):
    SUMMARY = "summary"
    DATASETS = "datasets"
    SCHEMA = "schema"
    COLUMNS = "columns"
    ACCEPTANCE = "acceptance"
    QUALITY = "quality"
    EXECUTION = "execution"
    RECORDS = "evaluated_records"
    MISMATCHES = "mismatched_records"
    CELLS = "mismatched_cells"
    SOURCE_ONLY = "source_only"
    TARGET_ONLY = "target_only"
    INVALID_KEYS = "invalid_keys"
    DUPLICATES = "duplicates"
    ERRORS = "conversion_errors"
    DEDUPLICATION = "deduplication"
    RULE_MATCHES = "rule_matches"
    TRACEABILITY = "traceability"
    CONFIGURATION = "applied_configuration"
    GROUPS = "keyless_groups"
    SURPLUS_GROUPS = "keyless_surplus_groups"
    ERROR_PAIR_CELLS = "retained_error_pair_cells"
    EVALUATED_CELLS = "evaluated_cells"


class Scope(StrEnum):
    COMPLETE = "complete"
    FILTERED = "filtered"


class Values(StrEnum):
    ORIGINAL = "original"
    PREPARED = "prepared"
    BOTH = "both"


class RecordLayout(StrEnum):
    SUMMARY = "record_summary"
    SIDE_BY_SIDE = "side_by_side"
    BOTH = "both"


type SectionQuery = PairQuery | OriginalQuery | DiagnosticQuery | DuplicateQuery | OccurrenceQuery
_SUMMARY = frozenset(list(ReportSection)[:7]) | {ReportSection.CONFIGURATION}
DETAIL = frozenset(ReportSection) - _SUMMARY
_DISC = frozenset(
    {
        ReportSection.MISMATCHES,
        ReportSection.CELLS,
        ReportSection.SOURCE_ONLY,
        ReportSection.TARGET_ONLY,
        ReportSection.INVALID_KEYS,
        ReportSection.DUPLICATES,
        ReportSection.ERRORS,
        ReportSection.SURPLUS_GROUPS,
    }
)
_PAIRED = {
    ReportSection.RECORDS,
    ReportSection.MISMATCHES,
    ReportSection.CELLS,
    ReportSection.SOURCE_ONLY,
    ReportSection.TARGET_ONLY,
    ReportSection.ERROR_PAIR_CELLS,
    ReportSection.EVALUATED_CELLS,
}
_KEYLESS = {ReportSection.GROUPS, ReportSection.SURPLUS_GROUPS}
_KEYED = {ReportSection.INVALID_KEYS, ReportSection.DUPLICATES}


def applicable_sections(mode: ComparisonMode, *, deduplication: bool) -> frozenset[ReportSection]:
    sections = frozenset(ReportSection)
    sections -= _PAIRED if mode is ComparisonMode.KEYLESS else _KEYLESS
    if mode is not ComparisonMode.KEY_BASED:
        sections -= _KEYED
    if not deduplication:
        sections -= {ReportSection.DEDUPLICATION}
    return sections


def preset(
    report_type: ReportType, applicable: frozenset[ReportSection]
) -> frozenset[ReportSection]:
    match report_type:
        case ReportType.SUMMARY:
            return _SUMMARY & applicable
        case ReportType.DETAILED:
            return applicable - {ReportSection.SURPLUS_GROUPS, ReportSection.EVALUATED_CELLS}
        case ReportType.DISCREPANCY:
            return (_SUMMARY | _DISC) & applicable
        case ReportType.CUSTOM:
            return frozenset({ReportSection.EXECUTION})
    raise ValueError("Choose a supported report type.")


@dataclass(frozen=True, slots=True)
class CsvOptions:
    delimiter: str = ","
    encoding: str = "utf-8-sig"
    raw: bool = False
    package: bool = True
    acknowledge_raw: bool = False

    def __post_init__(self) -> None:
        if self.delimiter != "\t" and (
            len(self.delimiter) != 1
            or not self.delimiter.isprintable()
            or self.delimiter in ('"', " ")
        ):
            raise ValueError("Choose a supported CSV delimiter.")
        if self.encoding not in ("utf-8-sig", "utf-8", "utf-16", "cp1252"):
            raise ValueError("Choose a supported CSV encoding.")
        try:
            self.delimiter.encode(self.encoding)
        except UnicodeEncodeError:
            raise ValueError("Choose a delimiter supported by the CSV encoding.") from None
        if self.raw and not self.acknowledge_raw:
            raise ValueError("Acknowledge that raw CSV can execute formulas in spreadsheets.")


@dataclass(frozen=True, slots=True)
class JsonOptions:
    pretty: bool = True


@dataclass(frozen=True, slots=True)
class ExcelOptions:
    charts: bool = True


@dataclass(frozen=True, slots=True)
class PdfOptions:
    landscape: bool = False
    charts: bool = True


@dataclass(frozen=True, slots=True)
class HtmlOptions:
    charts: bool = True


type FormatOptions = CsvOptions | ExcelOptions | JsonOptions | PdfOptions | HtmlOptions
_OPTIONS = {
    ReportFormat.EXCEL: ExcelOptions,
    ReportFormat.CSV: CsvOptions,
    ReportFormat.JSON: JsonOptions,
    ReportFormat.PDF: PdfOptions,
    ReportFormat.HTML: HtmlOptions,
}
_DEVICES = re.compile(r"(?i)(?:aux|con|nul|prn|com[1-9]|lpt[1-9])(?:\.|$)")
_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,119}\Z")


def safe_filename(name: str) -> str:
    if not _FILENAME.fullmatch(name) or name.endswith((" ", ".")) or _DEVICES.match(name):
        raise ValueError(
            "Use a safe filename with letters, digits, spaces, periods, dashes or underscores."
        )
    return name


@dataclass(frozen=True, slots=True)
class ExportSettings:
    report_type: ReportType
    format: ReportFormat
    sections: frozenset[ReportSection]
    scope: Scope = Scope.COMPLETE
    filters: tuple[tuple[ReportSection, SectionQuery], ...] = ()
    values: Values = Values.ORIGINAL
    columns: tuple[ColumnBinding, ...] | None = None
    layout: RecordLayout = RecordLayout.SUMMARY
    detail_limit: int | None = None
    full: bool = False
    options: FormatOptions | None = None
    filename: str | None = None

    def limit(self) -> int | None:
        if self.full or self.format is ReportFormat.PDF:
            return None
        if self.detail_limit is not None:
            return self.detail_limit
        return {ReportFormat.EXCEL: 10_000, ReportFormat.HTML: 100}.get(self.format)

    def validate(self, applicable: frozenset[ReportSection]) -> ReportType:
        if not isinstance(self.report_type, ReportType) or not isinstance(
            self.format, ReportFormat
        ):
            raise ValueError("Choose a supported report type and format.")
        if not isinstance(self.scope, Scope) or not isinstance(self.values, Values):
            raise ValueError("Choose a supported scope and value representation.")
        if not isinstance(self.layout, RecordLayout):
            raise ValueError("Choose a supported evaluated-record layout.")
        if ReportSection.EXECUTION not in self.sections or not self.sections <= applicable:
            raise ValueError("Include execution details and select only applicable sections.")
        kind = self.report_type
        if self.sections != preset(kind, applicable):
            kind = ReportType.CUSTOM
        if self.format is ReportFormat.PDF and (
            not self.sections <= _SUMMARY or self.detail_limit is not None or self.full
        ):
            raise ValueError("PDF supports summary sections without detail limits.")
        if self.layout is not RecordLayout.SUMMARY and (
            self.format is not ReportFormat.EXCEL or ReportSection.RECORDS not in self.sections
        ):
            raise ValueError("Evaluated-record layout is available for Excel evaluated records.")
        if self.full and self.detail_limit is not None:
            raise ValueError("Choose full detail or a detail limit.")
        if self.detail_limit is not None and (
            type(self.detail_limit) is not int or self.detail_limit < 1
        ):
            raise ValueError("Choose a positive detail limit.")
        if self.format is ReportFormat.HTML and (self.full or (self.limit() or 0) > 100):
            raise ValueError("HTML permits 1–100 detail entries per section.")
        if self.options is not None and type(self.options) is not _OPTIONS.get(self.format):
            raise ValueError("Format preferences must match the selected format.")
        if self.scope is Scope.COMPLETE and self.filters:
            raise ValueError("Choose Filtered Results to apply section filters.")
        sections = [section for section, _ in self.filters]
        if len(set(sections)) != len(sections) or not set(sections) <= self.sections & DETAIL:
            raise ValueError("Apply one filter to each applicable selected detail section.")
        if self.columns is not None and len(set(self.columns)) != len(self.columns):
            raise ValueError("Choose distinct optional columns.")
        if self.filename is not None:
            name = safe_filename(self.filename)
            if not name.lower().endswith("." + self.format.value):
                raise ValueError("Use the extension of the selected report format.")
        return kind

    def default_name(self, kind: ReportType, started_at: datetime, exported_at: datetime) -> str:
        stamp = "%Y%m%dT%H%M%S%f"
        return self.filename or (
            f"{kind.value}-{started_at:{stamp}}-{exported_at:{stamp}}.{self.format.value}"
        )


@dataclass(frozen=True, slots=True)
class ExportIntent:
    execution_id: UUID
    settings: ExportSettings

    @classmethod
    def from_investigation(
        cls,
        execution_id: UUID,
        format: ReportFormat,
        section: ReportSection,
        query: SectionQuery,
        values: Values,
    ) -> "ExportIntent":
        return cls(
            execution_id,
            ExportSettings(
                ReportType.CUSTOM,
                format,
                frozenset({ReportSection.EXECUTION, section}),
                Scope.FILTERED,
                ((section, query),),
                values,
            ),
        )
