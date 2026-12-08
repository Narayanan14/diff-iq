"""Headless Excel ingestion with bounded raw SpreadsheetML reads."""

import zlib
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, replace
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

import polars as pl

from diffiq.domain.dataset import (
    ColumnDescriptor,
    Dataset,
    DatasetIdentity,
    Diagnostic,
    RecordLocation,
    ValueKind,
)
from diffiq.domain.excel_evidence import ExcelEvidence, ExcelFormula
from diffiq.domain.sources import SourceFormat
from diffiq.ingestion.excel import ArchiveLimits, open_excel
from diffiq.ingestion.excel_cells import (
    CellRange,
    CellValue,
    Coordinate,
    ExcelCell,
    RangeIndex,
    cell_failure,
    cell_range,
    check_coordinate,
    coordinate,
)
from diffiq.ingestion.excel_formulas import FormulaCatalog
from diffiq.ingestion.excel_parts import SupportingParts, supporting_parts, uint
from diffiq.ingestion.excel_xml import elements, excel_limit
from diffiq.services.dataset_selection import SelectionError
from diffiq.services.ingestion_contracts import (
    EffectiveExcelSettings,
    ExcelErrorPolicy,
    ExcelIngestionLimits,
    ExcelSettings,
    FormulaMode,
    IngestionError,
)

_VALUE = pl.Struct(
    {
        "kind": pl.String,
        "stored_type": pl.String,
        "lexical": pl.String,
        "text": pl.String,
        "boolean": pl.Boolean,
        "style_id": pl.UInt32,
    }
)
_LINEAGE = {"record_id": pl.UInt64, "worksheet_row": pl.UInt64, "ingested_row": pl.UInt64}
_PARTS = (("sheetData", "*"), ("mergeCells", "*"))


@dataclass(frozen=True, slots=True)
class _Row:
    number: int
    cells: list[ExcelCell]


@dataclass(frozen=True, slots=True)
class _Sheet:
    last_row: int
    merges: tuple[CellRange, ...]
    merge_lookup: RangeIndex[CellRange]
    formulas: FormulaCatalog


def parse_excel(
    content: bytes,
    identity: DatasetIdentity,
    settings: ExcelSettings,
    *,
    limits: ExcelIngestionLimits | None = None,
    archive_limits: ArchiveLimits | None = None,
) -> Dataset[EffectiveExcelSettings]:
    bounds = limits or ExcelIngestionLimits()
    try:
        _validate_request(content, identity, settings, bounds)
        with open_excel(content, archive_limits or ArchiveLimits()) as (archive, workbook):
            part = next(
                (sheet for sheet in workbook.sheets if sheet.worksheet.name == identity.worksheet),
                None,
            )
            if part is None:
                raise IngestionError(
                    Diagnostic("WORKSHEET_UNAVAILABLE", "Select an available worksheet and retry.")
                )
            support = supporting_parts(archive, workbook, bounds)
            sheet = _index_sheet(archive, part.path, workbook.namespace, bounds)
            return _materialize(
                _sheet_elements(archive, part.path, workbook.namespace, bounds),
                sheet,
                support,
                identity,
                settings,
                workbook.namespace,
                bounds,
            )
    except IngestionError as error:
        raise IngestionError(
            replace(error.diagnostic, side=identity.side, worksheet=identity.worksheet)
        ) from None
    except SelectionError as error:
        raise IngestionError(
            Diagnostic(
                "EXCEL_ARCHIVE", str(error), side=identity.side, worksheet=identity.worksheet
            )
        ) from None
    except (
        BadZipFile,
        ET.ParseError,
        KeyError,
        IndexError,
        ValueError,
        RuntimeError,
        OSError,
        EOFError,
        zlib.error,
    ):
        raise IngestionError(
            Diagnostic(
                "INVALID_EXCEL",
                "Workbook data could not be read. Save as a valid .xlsx workbook and upload it again.",
                side=identity.side,
                worksheet=identity.worksheet,
            )
        ) from None


def _validate_request(
    content: bytes, identity: DatasetIdentity, settings: ExcelSettings, limits: ExcelIngestionLimits
) -> None:
    if (
        identity.source_format is not SourceFormat.EXCEL
        or not identity.worksheet
        or len(content) != identity.size_bytes
    ):
        raise IngestionError(
            Diagnostic("WORKSHEET_UNAVAILABLE", "Select the original workbook and worksheet again.")
        )
    header = settings.header_row
    if header is not None and (type(header) is not int or not 1 <= header <= limits.row_coordinate):
        raise IngestionError(
            Diagnostic("INVALID_HEADER", "Choose a positive worksheet header row or use no header.")
        )
    if (
        type(settings.footer_rows) is not int
        or not 0 <= settings.footer_rows <= limits.row_coordinate
    ):
        raise IngestionError(Diagnostic("INVALID_FOOTER", "Enter a valid number of footer rows."))
    if not isinstance(settings.formula_mode, FormulaMode) or not isinstance(
        settings.errors, ExcelErrorPolicy
    ):
        raise IngestionError(
            Diagnostic("INVALID_EXCEL_SETTINGS", "Choose supported Excel reading settings.")
        )


def _sheet_elements(
    archive: ZipFile, path: str, namespace: str, limits: ExcelIngestionLimits
) -> Iterator[_Row | CellRange]:
    prefix = f"{{{namespace}}}"
    value_tags = {prefix + tag for tag in ("f", "v", "is")}
    allowed_tags = value_tags | {prefix + "extLst"}
    row_number = 0
    cells_seen = 0
    for element in elements(archive, path, namespace, "worksheet", _PARTS, limits, worksheet=True):
        if element.tag == prefix + "mergeCell":
            if len(element):
                raise BadZipFile
            yield cell_range(element.attrib["ref"], limits)
            continue
        if element.tag != prefix + "row":
            raise BadZipFile
        current = uint(element.attrib["r"]) if "r" in element.attrib else row_number + 1
        if current <= row_number:
            raise BadZipFile
        row_number = current
        if row_number > 1_048_576:
            raise BadZipFile
        if row_number > limits.row_coordinate:
            raise IngestionError(
                Diagnostic(
                    "EXCEL_LIMIT",
                    "The stored worksheet row exceeds ingestion limits. Use a smaller worksheet.",
                    RecordLocation(worksheet_row=row_number),
                )
            )
        previous_column = 0
        cells = []
        for raw in element:
            if raw.tag == prefix + "extLst":
                continue
            if raw.tag != prefix + "c":
                raise BadZipFile
            cells_seen += 1
            if cells_seen > limits.scanned_cells:
                raise excel_limit("stored cell count")
            address = (
                coordinate(raw.attrib["r"], limits)
                if "r" in raw.attrib
                else Coordinate(row_number, previous_column + 1)
            )
            check_coordinate(address, limits)
            if address.row != row_number or address.column <= previous_column:
                raise cell_failure(
                    "INVALID_EXCEL_CELL",
                    "Worksheet cell positions are inconsistent. Correct and re-save the workbook.",
                    address,
                )
            previous_column = address.column
            child_tags = [child.tag for child in raw]
            if set(child_tags) - allowed_tags or any(
                child_tags.count(tag) > 1 for tag in value_tags
            ):
                raise cell_failure(
                    "INVALID_EXCEL_CELL", "The stored cell structure is unsupported.", address
                )
            cells.append(ExcelCell(address, raw, prefix))
        yield _Row(row_number, cells)


def _index_sheet(
    archive: ZipFile, path: str, namespace: str, limits: ExcelIngestionLimits
) -> _Sheet:
    merges: list[CellRange] = []
    merge_lookup: RangeIndex[CellRange] = RangeIndex(limits.formula_range_cells)
    formulas = FormulaCatalog(limits)
    last = 0
    for entry in _sheet_elements(archive, path, namespace, limits):
        if isinstance(entry, CellRange):
            if len(merges) >= limits.merge_ranges:
                raise excel_limit("merged range count")
            merges.append(entry)
            merge_lookup.add(entry, entry)
            continue
        last = max(last, entry.number)
        for cell in entry.cells:
            formula = cell.child("f")
            if formula is not None:
                last = max(last, formulas.add(cell, formula))
    merge_lookup.seal()
    formulas.seal()
    return _Sheet(last, tuple(merges), merge_lookup, formulas)


class _Output:
    def __init__(self, limits: ExcelIngestionLimits) -> None:
        self.limits = limits
        self.header: dict[int, CellValue] = {}
        self.positions: set[int] = set()
        self.kinds: dict[int, set[ValueKind]] = {}
        self.rows: list[tuple[int, dict[int, CellValue]]] = []
        self.batches: list[pl.DataFrame] = []
        self.lineage: list[pl.DataFrame] = []
        self.row_count = 0
        self.total_chars = 0
        self.batch_chars = 0

    def append(self, number: int, row: dict[int, CellValue]) -> None:
        self.row_count += 1
        self.positions.update(row)
        if self.row_count * len(self.positions) > self.limits.output_cells:
            raise excel_limit("projected cell count")
        chars = sum(len(value.lexical or "") + len(value.text or "") for value in row.values())
        self.total_chars += chars
        if self.total_chars > self.limits.output_characters:
            raise excel_limit("projected value size")
        self.batch_chars += chars
        for position, value in row.items():
            self.kinds.setdefault(position, set()).add(value.kind)
        self.rows.append((number, row))
        if (
            len(self.rows) >= self.limits.batch_rows
            or self.batch_chars >= self.limits.batch_characters
        ):
            self.flush()

    def flush(self) -> None:
        if not self.rows:
            return
        columns = sorted({position for _, row in self.rows for position in row})
        # A temporary position column keeps the row count of all-null batches.
        original = [number for number, _ in self.rows]
        frame = pl.DataFrame({"_position": original}, schema={"_position": pl.UInt64})
        for position in columns:
            values = [row.get(position) for _, row in self.rows]
            frame = frame.with_columns(
                pl.Series(
                    _column_id(position),
                    [value._asdict() if value is not None else None for value in values],
                    dtype=_VALUE,
                )
            )
        self.batches.append(frame)
        first = self.row_count - len(self.rows) + 1
        self.lineage.append(
            pl.DataFrame(
                {
                    "record_id": original,
                    "worksheet_row": original,
                    "ingested_row": range(first, self.row_count + 1),
                },
                schema=_LINEAGE,
            )
        )
        self.rows.clear()
        self.batch_chars = 0

    def finish(self) -> tuple[tuple[ColumnDescriptor, ...], pl.DataFrame, pl.DataFrame]:
        if not self.positions:
            raise IngestionError(
                Diagnostic(
                    "EMPTY_DATASET",
                    "This worksheet has no usable headers or data. Change the settings or worksheet.",
                )
            )
        self.flush()
        descriptors = []
        for position in sorted(self.positions):
            header = self.header.get(position)
            original = header.label if header is not None else None
            label = original if original is not None and original.strip() else None
            kinds = self.kinds.get(position, set())
            descriptors.append(
                ColumnDescriptor(
                    _column_id(position),
                    position,
                    label or f"column_{position}",
                    label is None,
                    next(iter(kinds)) if len(kinds) == 1 else None,
                    original,
                )
            )
        schema = {column.internal_id: _VALUE for column in descriptors}
        # Include zero-row header-only columns in diagonal concatenation.
        values = (
            pl.concat([pl.DataFrame(schema=schema), *self.batches], how="diagonal").select(*schema)
            if self.batches
            else pl.DataFrame(schema=schema)
        )
        lineage = pl.concat(self.lineage) if self.lineage else pl.DataFrame(schema=_LINEAGE)
        return tuple(descriptors), values, lineage


def _column_id(position: int) -> str:
    return f"c{position}"


def _scope(sheet: _Sheet, settings: ExcelSettings) -> tuple[int, int]:
    header = settings.header_row
    if header is not None and sheet.last_row and header > sheet.last_row:
        raise IngestionError(
            Diagnostic("INVALID_HEADER", "Choose a header row within the worksheet.")
        )
    start = (header or 0) + 1
    end = max(sheet.last_row, header or 0) - settings.footer_rows
    if end < start - 1:
        raise IngestionError(Diagnostic("INVALID_FOOTER", "Skip fewer footer rows."))
    return start, end


def _materialize(
    entries: Iterator[_Row | CellRange],
    sheet: _Sheet,
    support: SupportingParts,
    identity: DatasetIdentity,
    settings: ExcelSettings,
    namespace: str,
    limits: ExcelIngestionLimits,
) -> Dataset[EffectiveExcelSettings]:
    first, end = _scope(sheet, settings)
    output = _Output(limits)
    missing = (
        sheet.formulas.expected_members(settings.header_row or first, end)
        if settings.formula_mode is FormulaMode.CACHED_VALUES
        else {}
    )
    formulas: list[ExcelFormula] = []
    formula_chars = 0
    error_count = 0
    first_error: RecordLocation | None = None
    next_row = first
    for entry in entries:
        if isinstance(entry, CellRange) or entry.number < (settings.header_row or first):
            continue
        if entry.number > end:
            continue
        header = entry.number == settings.header_row
        row = {}
        for cell in entry.cells:
            value, formula = _effective_cell(cell, sheet, support, settings, header)
            missing.pop(cell.coordinate, None)
            if formula is not None:
                formula_chars += (
                    len(formula.expression or "")
                    + len(formula.cache_lexical or "")
                    + sum(len(key) + len(item) for key, item in formula.attributes)
                )
                if formula_chars > limits.output_characters:
                    raise excel_limit("formula evidence size")
                formulas.append(formula)
            if value is None:
                continue
            if value.kind is ValueKind.EXCEL_ERROR:
                error_count += 1
                first_error = first_error or RecordLocation(
                    worksheet_row=cell.coordinate.row, cell=cell.coordinate.ref
                )
            row[cell.coordinate.column] = value
        if header:
            output.header = row
            output.positions.update(
                position for position, value in row.items() if value.label.strip()
            )
            continue
        if not settings.ignore_empty_rows:
            for number in range(next_row, entry.number):
                output.append(number, {})
        if row or not settings.ignore_empty_rows:
            output.append(entry.number, row)
        next_row = entry.number + 1
    if missing:
        raise cell_failure(
            "MISSING_FORMULA_CACHE",
            "A formula range member has no stored result. Recalculate, save and upload the workbook again, or choose formula text.",
            min(missing),
        )
    if not settings.ignore_empty_rows:
        for number in range(next_row, end + 1):
            output.append(number, {})
    columns, values, lineage = output.finish()
    evidence = ExcelEvidence(
        support.epoch,
        namespace,
        support.styles,
        tuple(span.ref for span in sheet.merges),
        tuple(formulas),
    )
    warnings = _warnings(sheet, settings, columns, values.height, end, error_count, first_error)
    return Dataset(
        identity,
        EffectiveExcelSettings(settings, evidence),
        columns,
        values,
        lineage,
        tuple(
            replace(warning, side=identity.side, worksheet=identity.worksheet)
            for warning in warnings
        ),
    )


def _effective_cell(
    cell: ExcelCell, sheet: _Sheet, support: SupportingParts, settings: ExcelSettings, header: bool
) -> tuple[CellValue | None, ExcelFormula | None]:
    location = cell.coordinate
    cached = cell.child("v")
    if header and cell.stored_type == "e" and cached is not None and cached.text:
        raise cell_failure(
            "EXCEL_HEADER_ERROR",
            "The configured header contains a typed Excel error. Correct the workbook, choose another header row, or use no header.",
            location,
        )
    merge = sheet.merge_lookup.get(location)
    if (
        merge
        and merge.first != location
        and any(cell.child(tag) is not None for tag in ("f", "v", "is"))
    ):
        raise cell_failure(
            "EXCEL_MERGE_INCONSISTENT",
            "A merged range contains an unexpected stored non-anchor value. Correct the merge and re-upload.",
            location,
        )
    try:
        value, formula = sheet.formulas.read(cell, support, settings.formula_mode)
    except IngestionError:
        raise
    except (BadZipFile, KeyError, IndexError, ValueError):
        raise cell_failure(
            "INVALID_EXCEL_CELL",
            "A stored Excel value is invalid. Correct the cell and re-upload.",
            location,
        ) from None
    if (
        value is not None
        and value.kind is ValueKind.EXCEL_ERROR
        and settings.errors is ExcelErrorPolicy.REJECT
    ):
        raise cell_failure(
            "EXCEL_CELL_ERROR",
            f"Excel reported {value.lexical}. Correct the workbook or choose to preserve Excel errors.",
            location,
        )
    return value, formula


def _warnings(
    sheet: _Sheet,
    settings: ExcelSettings,
    columns: tuple[ColumnDescriptor, ...],
    count: int,
    end: int,
    error_count: int,
    first_error: RecordLocation | None,
) -> list[Diagnostic]:
    warnings = []
    if settings.formula_mode is FormulaMode.CACHED_VALUES:
        warnings.append(
            Diagnostic("CACHED_VALUES_MAY_BE_STALE", "Cached formula values may be stale.")
        )
    if not count:
        warnings.append(
            Diagnostic("HEADER_ONLY", "The worksheet has usable columns and zero data records.")
        )
    if any(n > 1 for n in Counter(column.label.casefold() for column in columns).values()):
        warnings.append(
            Diagnostic(
                "DUPLICATE_LABELS", "Column names are ambiguous. Review them before mapping."
            )
        )
    if error_count:
        warnings.append(
            Diagnostic(
                "EXCEL_ERRORS_PRESERVED",
                f"Preserved {error_count} typed Excel errors.",
                first_error,
            )
        )
    start = settings.header_row or 1
    if any(
        span.first.row <= end
        and span.last.row >= start
        and any(span.first.column <= column.position <= span.last.column for column in columns)
        for span in sheet.merges
    ):
        warnings.append(
            Diagnostic("MERGED_RANGES", "Merged ranges retain original values without expansion.")
        )
    return warnings
