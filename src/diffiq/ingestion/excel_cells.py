"""Original worksheet coordinates and lossless scalar decoding."""

import re
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import NamedTuple
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from openpyxl.styles.numbers import is_date_format, is_timedelta_format  # type: ignore[import-untyped]
from openpyxl.utils.cell import (  # type: ignore[import-untyped]
    column_index_from_string,
    get_column_letter,
)

from diffiq.domain.dataset import Diagnostic, RecordLocation, ValueKind
from diffiq.ingestion.excel_parts import SupportingParts, decode_text, rich_text, uint
from diffiq.ingestion.excel_xml import excel_limit
from diffiq.services.ingestion_contracts import ExcelIngestionLimits, IngestionError

_REFERENCE = re.compile(r"([A-Z]{1,3})([1-9][0-9]{0,6})")
_INTEGER = re.compile(r"[+-]?[0-9]+")
_NUMERIC = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")
_ERROR = re.compile(r"#[A-Z0-9_/.?!]{1,30}")
_FORMAT_LITERALS = re.compile(r'"[^"]*"|\\.|\[[^\]]*\]|_.|\*.')


class Coordinate(NamedTuple):
    row: int
    column: int

    @property
    def ref(self) -> str:
        return f"{get_column_letter(self.column)}{self.row}"


@dataclass(frozen=True, slots=True)
class CellRange:
    first: Coordinate
    last: Coordinate
    ref: str

    def contains(self, coordinate: Coordinate) -> bool:
        return (
            self.first.row <= coordinate.row <= self.last.row
            and self.first.column <= coordinate.column <= self.last.column
        )


class RangeIndex[T]:
    def __init__(self, row_budget: int) -> None:
        self._budget = row_budget
        self._rows: dict[int, list[tuple[CellRange, T]]] = {}

    def add(self, span: CellRange, value: T) -> None:
        height = span.last.row - span.first.row + 1
        self._budget -= height
        if self._budget < 0:
            raise excel_limit("range metadata")
        for row in range(span.first.row, span.last.row + 1):
            self._rows.setdefault(row, []).append((span, value))

    def seal(self) -> None:
        for entries in self._rows.values():
            entries.sort(key=lambda entry: entry[0].first.column)
            for (previous, _), (current, _) in zip(entries, entries[1:]):
                if previous.last.column >= current.first.column:
                    raise cell_failure(
                        "EXCEL_RANGE_OVERLAP",
                        "Workbook ranges overlap inconsistently. Correct the ranges and re-upload.",
                        current.first,
                    )

    def get(self, coordinate: Coordinate) -> T | None:
        entries = self._rows.get(coordinate.row)
        if entries:
            index = bisect_right(
                entries, coordinate.column, key=lambda entry: entry[0].first.column
            )
            if index and entries[index - 1][0].contains(coordinate):
                return entries[index - 1][1]
        return None


def coordinate(raw: str, limits: ExcelIngestionLimits) -> Coordinate:
    found = _REFERENCE.fullmatch(raw)
    if found is None:
        raise BadZipFile
    result = Coordinate(int(found[2]), column_index_from_string(found[1]))
    check_coordinate(result, limits)
    return result


def check_coordinate(value: Coordinate, limits: ExcelIngestionLimits) -> None:
    if value.row > 1_048_576 or value.column > 16_384:
        raise BadZipFile
    if value.row > limits.row_coordinate or value.column > limits.column_coordinate:
        raise cell_failure(
            "EXCEL_LIMIT",
            "The stored worksheet coordinates exceed ingestion limits. Use a smaller worksheet.",
            value,
        )


def cell_range(raw: str, limits: ExcelIngestionLimits) -> CellRange:
    left, separator, right = raw.partition(":")
    first = coordinate(left, limits)
    last = coordinate(right, limits) if separator else first
    if first.row > last.row or first.column > last.column:
        raise BadZipFile
    return CellRange(first, last, raw)


def cell_failure(code: str, message: str, cell: Coordinate) -> IngestionError:
    return IngestionError(
        Diagnostic(code, message, RecordLocation(worksheet_row=cell.row, cell=cell.ref))
    )


@dataclass(frozen=True, slots=True)
class ExcelCell:
    coordinate: Coordinate
    element: ET.Element
    prefix: str

    def child(self, tag: str) -> ET.Element | None:
        matches = self.element.findall(self.prefix + tag)
        if len(matches) > 1:
            raise BadZipFile
        return matches[0] if matches else None

    @property
    def stored_type(self) -> str:
        return self.element.get("t", "n")

    @property
    def style_id(self) -> int:
        return uint(self.element.get("s", "0"))


class CellValue(NamedTuple):
    kind: ValueKind
    stored_type: str
    lexical: str | None
    text: str | None
    boolean: bool | None
    style_id: int

    @property
    def label(self) -> str:
        if self.kind is ValueKind.BOOLEAN:
            return "TRUE" if self.boolean else "FALSE"
        return self.text if self.text is not None else (self.lexical or "")


def _number_kind(raw: str, format_code: str | None) -> ValueKind:
    if format_code:
        if is_timedelta_format(format_code):
            return ValueKind.DURATION
        if is_date_format(format_code):
            cleaned = _FORMAT_LITERALS.sub("", format_code.split(";", 1)[0]).lower()
            has_date = any(token in cleaned for token in "yd")
            has_time = any(token in cleaned for token in "hs")
            if has_time:
                return ValueKind.DATETIME if has_date else ValueKind.TIME
            return ValueKind.DATE
    return ValueKind.INTEGER if _INTEGER.fullmatch(raw) else ValueKind.DECIMAL


def _iso_kind(raw: str) -> ValueKind:
    # Validate the lexical value but do not convert or introduce a timezone.
    if "T" in raw or "t" in raw:
        datetime.fromisoformat(raw)
        return ValueKind.DATETIME
    if ":" in raw:
        time.fromisoformat(raw)
        return ValueKind.TIME
    date.fromisoformat(raw)
    return ValueKind.DATE


def stored_value(
    cell: ExcelCell, parts: SupportingParts, limits: ExcelIngestionLimits
) -> CellValue | None:
    style = parts.styles[cell.style_id]
    raw_value = cell.child("v")
    inline = cell.child("is")
    stored_type = cell.stored_type
    if stored_type == "inlineStr":
        if raw_value is not None:
            raise BadZipFile
        if inline is None:
            return None
        inline_text = rich_text(inline, cell.prefix)
        lexical = rich_text(inline, cell.prefix, decode=False)
        if len(inline_text) > limits.field_characters:
            raise excel_limit("inline string")
        return CellValue(ValueKind.TEXT, stored_type, lexical, inline_text, None, cell.style_id)
    if inline is not None:
        raise BadZipFile
    if raw_value is None:
        if stored_type == "e":
            raise BadZipFile
        return None
    if len(raw_value):
        raise BadZipFile
    raw = raw_value.text or ""
    text: str | None = None
    boolean: bool | None = None
    match stored_type:
        case "str":
            kind, text = ValueKind.TEXT, decode_text(raw)
        case "s":
            kind, text = ValueKind.TEXT, parts.strings[uint(raw)]
        case "b" if raw in ("0", "1"):
            kind, boolean = ValueKind.BOOLEAN, raw == "1"
        case "n" if _NUMERIC.fullmatch(raw):
            kind = _number_kind(raw, style.number_format)
        case "d":
            kind = _iso_kind(raw)
        case "e" if _ERROR.fullmatch(raw):
            kind = ValueKind.EXCEL_ERROR
        case _:
            raise BadZipFile
    return CellValue(kind, stored_type, raw, text, boolean, cell.style_id)
