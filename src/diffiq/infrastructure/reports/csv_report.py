"""Incremental CSV sections and an integrity-checked optional ZIP package."""

import codecs
import csv
import io
import json
from collections.abc import Callable, Iterator
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from hashlib import sha256
from pathlib import PurePath
from unicodedata import category
from uuid import UUID
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from diffiq.domain.result_metrics import Metric
from diffiq.infrastructure.reports.encoding import (
    MIB,
    SequentialOutput,
    coverage,
    dump,
    identity,
    invalid,
    reserve,
    rows,
)
from diffiq.infrastructure.reports.tables import METRIC_HEADERS, DetailTable, flatten
from diffiq.services.export_projection import ReportPreview, SectionPreview
from diffiq.services.export_service import (
    Artifact,
    ArtifactSink,
    ExportFailure,
    ExportRejected,
    ReportInput,
    WriterEstimate,
)
from diffiq.services.export_settings import (
    DETAIL,
    CsvOptions,
    ReportFormat,
    ReportSection,
    safe_filename,
)

_PREFIX = ("Row Kind", "Execution ID", "Report Metadata")
_DANGEROUS = frozenset("=+-@＝＋－＠\t\r\n")
_MANIFEST = "manifest.json"


def _spreadsheet_text(value: str, *, raw: bool) -> str:
    if not raw:
        if value.startswith("'"):
            return "'" + value
        for character in value:
            if character in _DANGEROUS:
                return "'" + value
            if not character.isspace() and category(character) not in ("Cc", "Cf"):
                break
    return value


def encode_cell(value: object, *, raw: bool) -> str:
    if value is None:
        return r"\N"
    if isinstance(value, Enum):
        value = value.value
    if isinstance(value, str):
        if value.startswith("\\"):
            return "\\" + value
        return _spreadsheet_text(value, raw=raw)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, Decimal, Fraction, UUID)):
        return str(value)
    if isinstance(value, Metric):
        if value.value is None:
            return "N/A"
        return str(value.value)
    return dump(value)


def decode_text(value: str, *, raw: bool) -> str | None:
    """Reverse the null and formula conventions after decoding with csv.reader."""
    if value == r"\N":
        return None
    if value.startswith("\\\\") or (not raw and value.startswith("'")):
        return value[1:]
    return value


def _options(preview: ReportPreview) -> CsvOptions:
    value = preview.metadata.settings.options
    return value if isinstance(value, CsvOptions) else CsvOptions()


def _serialization(options: CsvOptions) -> dict[str, object]:
    return {
        "delimiter": options.delimiter,
        "encoding": options.encoding,
        "line_ending": "CRLF",
        "quote": '"',
        "null": r"\N",
        "leading_backslash": "doubled in text",
        "spreadsheet_safe": not options.raw,
        "warning": "Raw CSV values may execute as spreadsheet formulas." if options.raw else None,
    }


def _names(report: ReportInput) -> tuple[str, ...]:
    sections = report.preview.sections
    if len(sections) == 1:
        return (report.filename,)
    names = tuple(f"{part.section.value}.csv" for part in sections)
    _validate_names(names)
    return names


def _validate_names(names: tuple[str, ...]) -> None:
    if len(set(name.casefold() for name in names)) != len(names) or any(
        name.casefold() == _MANIFEST for name in names
    ):
        raise invalid()
    try:
        for name in names:
            safe_filename(name)
            if not name.endswith(".csv"):
                raise invalid()
    except ValueError:
        raise invalid() from None


def _manifest(
    report: ReportInput, files: tuple[tuple[Artifact, bytes], ...], physical: tuple[int, ...]
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "checksum_algorithm": "SHA-256",
        **identity(report),
        "execution": report.preview.metadata,
        "coverage": [coverage(part) for part in report.preview.sections],
        "serialization": _serialization(_options(report.preview)),
        "files": [
            {
                "filename": artifact.name,
                "section": part.section,
                "bytes": artifact.size,
                "sha256": artifact.checksum,
                "entry_count": part.entries.selected,
                "contributor_count": part.contributors.selected if part.contributors else 0,
                "record_count": count,
            }
            for (artifact, _), part, count in zip(
                files, report.preview.sections, physical, strict=True
            )
        ],
    }


class _CsvOutput:
    def __init__(self, write: Callable[[bytes], None], options: CsvOptions) -> None:
        self.emit = write
        self.encode = codecs.getincrementalencoder(options.encoding)(errors="strict")

    def write(self, value: str) -> None:
        try:
            for offset in range(0, len(value), 16384):
                self.emit(self.encode.encode(value[offset : offset + 16384]))
        except UnicodeEncodeError:
            raise ExportRejected(
                ExportFailure.WRITE_FAILED,
                "The selected CSV encoding cannot represent all values. Choose UTF-8.",
            ) from None


class CsvReportWriter:
    format = ReportFormat.CSV

    def estimate(self, preview: ReportPreview) -> WriterEstimate:
        files = len(preview.sections)
        return reserve(files + int(files > 1 and _options(preview).package), working=32 * MIB)

    def write(
        self, report: ReportInput, sink: ArtifactSink
    ) -> tuple[tuple[ReportSection, int, int], ...]:
        options = _options(report.preview)
        counts = []
        physical = []
        for part, name in zip(report.preview.sections, _names(report), strict=True):
            table, headers = self._layout(report, part)
            written = members = data_rows = 0
            with sink.file(name) as emit:
                writer = csv.writer(_CsvOutput(emit, options), delimiter=options.delimiter)
                writer.writerow([encode_cell(header, raw=options.raw) for header in headers])
                writer.writerow(
                    [
                        "metadata",
                        str(report.preview.metadata.execution_id),
                        dump(self._metadata(report, part)),
                        *([r"\N"] * (len(headers) - len(_PREFIX))),
                    ]
                )

                def emit_row(kind: str, row: dict[str, object]) -> None:
                    nonlocal data_rows
                    row["Row Kind"] = kind
                    row["Execution ID"] = str(report.preview.metadata.execution_id)
                    cells = [encode_cell(row.get(header), raw=options.raw) for header in headers]
                    sink.check_working_bytes(sum(map(len, cells)) * 8)
                    if any(len(cell) > csv.field_size_limit() for cell in cells):
                        raise ExportRejected(
                            ExportFailure.RESOURCE_LIMIT,
                            "A CSV field exceeds the validation reader limit. Choose JSON.",
                        )
                    writer.writerow(cells)
                    data_rows += 1

                projections = rows(report, part.section)
                if table is None:
                    for value in projections:
                        written += 1
                        for row in flatten(value):
                            emit_row("aggregate", row)
                else:
                    groups = {gid: (a, f, s) for gid, a, f, s in part.group_counts}
                    for written, item in enumerate(projections, 1):
                        emit_row("entry", table.row(item, report, groups))
                    if part.contributors is not None:
                        for members, item in enumerate(
                            rows(report, part.section, contributors=True), 1
                        ):
                            emit_row("contributor", table.row(item, report, groups))
            counts.append((part.section, written, members))
            physical.append(data_rows)
        if options.package and len(counts) > 1:
            staged = sink.staged()
            with sink.file(self._archive_name(report)) as emit:
                with ZipFile(SequentialOutput(emit), mode="w", compression=ZIP_DEFLATED) as archive:
                    for info, data in staged:
                        with archive.open(info.name, mode="w") as member:
                            for offset in range(0, len(data), 65536):
                                sink.checkpoint()
                                member.write(memoryview(data)[offset : offset + 65536])
                    archive.writestr(
                        _MANIFEST, dump(_manifest(report, staged, tuple(physical))).encode()
                    )
        return tuple(counts)

    @staticmethod
    def _archive_name(report: ReportInput) -> str:
        return PurePath(report.filename).with_suffix(".zip").name

    @staticmethod
    def _metadata(report: ReportInput, part: SectionPreview) -> dict[str, object]:
        return {
            "schema_version": 1,
            **identity(report),
            "execution": report.preview.metadata,
            "coverage": coverage(part),
            "serialization": _serialization(_options(report.preview)),
        }

    @staticmethod
    def _layout(
        report: ReportInput, part: SectionPreview
    ) -> tuple[DetailTable | None, tuple[str, ...]]:
        if part.section not in DETAIL:
            return None, (*_PREFIX, *METRIC_HEADERS)
        table = DetailTable(report, part.section, grouped=part.contributors is not None)
        return table, (*_PREFIX, *(header for header in table.headers if header != "Execution ID"))

    def validate(self, report: ReportInput, artifacts: tuple[tuple[Artifact, bytes], ...]) -> None:
        names = _names(report)
        _validate_names(names)
        options = _options(report.preview)
        packaged = len(names) > 1 and options.package
        wanted = (*names, self._archive_name(report)) if packaged else names
        if tuple(info.name for info, _ in artifacts) != wanted:
            raise invalid()
        files = artifacts[: len(names)]
        execution_id = str(report.preview.metadata.execution_id)
        try:
            counts = tuple(
                self._validate_csv(report, part, data, execution_id, options)
                for part, (_, data) in zip(report.preview.sections, files, strict=True)
            )
            if packaged:
                self._validate_zip(report, artifacts[-1][1], files, counts)
        except (csv.Error, UnicodeError, BadZipFile, json.JSONDecodeError, StopIteration):
            raise invalid() from None

    def _validate_csv(
        self,
        report: ReportInput,
        part: SectionPreview,
        data: bytes,
        execution_id: str,
        options: CsvOptions,
    ) -> int:
        width = 0
        observed: dict[str, int] = {}
        table, headers = self._layout(report, part)
        with io.TextIOWrapper(io.BytesIO(data), encoding=options.encoding, newline="") as source:
            reader: Iterator[list[str]] = csv.reader(
                source, delimiter=options.delimiter, strict=True
            )
            header = next(reader)
            if header != [encode_cell(name, raw=options.raw) for name in headers]:
                raise invalid()
            width = len(header)
            metadata = next(reader)
            if (
                len(metadata) != width
                or metadata[:2] != ["metadata", execution_id]
                or metadata[2] != dump(self._metadata(report, part))
            ):
                raise invalid()
            for row in reader:
                report.checkpoint()
                if len(row) != width or row[1] != execution_id or row[0] == "metadata":
                    raise invalid()
                observed[row[0]] = observed.get(row[0], 0) + 1
        if table is None:
            expected = {
                "aggregate": sum(1 for value in rows(report, part.section) for _ in flatten(value))
            }
        else:
            expected = {
                "entry": part.entries.selected,
                "contributor": part.contributors.selected if part.contributors else 0,
            }
        if observed != {kind: count for kind, count in expected.items() if count}:
            raise invalid()
        return sum(observed.values())

    @staticmethod
    def _validate_zip(
        report: ReportInput,
        data: bytes,
        files: tuple[tuple[Artifact, bytes], ...],
        counts: tuple[int, ...],
    ) -> None:
        names = tuple(info.name for info, _ in files)
        _validate_names(names)
        with ZipFile(io.BytesIO(data)) as archive:
            if archive.namelist() != [*names, _MANIFEST]:
                raise invalid()
            for info, content in files:
                member = archive.getinfo(info.name)
                if member.file_size != info.size or info.size != len(content):
                    raise invalid()
                digest = sha256()
                with archive.open(member) as stream:
                    while block := stream.read(65536):
                        report.checkpoint()
                        digest.update(block)
                if digest.hexdigest() != info.checksum:
                    raise invalid()
            manifest = dump(_manifest(report, files, counts)).encode()
            if (
                archive.getinfo(_MANIFEST).file_size != len(manifest)
                or archive.read(_MANIFEST) != manifest
            ):
                raise invalid()
