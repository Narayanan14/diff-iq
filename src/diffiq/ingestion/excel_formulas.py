"""Interpret qualified formula metadata; never calculate workbook expressions."""

import re
from dataclasses import dataclass
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from openpyxl.formula.tokenizer import TokenizerError  # type: ignore[import-untyped]
from openpyxl.formula.translate import Translator, TranslatorError  # type: ignore[import-untyped]
from openpyxl.utils.cell import column_index_from_string  # type: ignore[import-untyped]

from diffiq.domain.dataset import ValueKind
from diffiq.domain.excel_evidence import ExcelFormula
from diffiq.ingestion.excel_cells import (
    CellRange,
    CellValue,
    Coordinate,
    ExcelCell,
    RangeIndex,
    cell_failure,
    cell_range,
    stored_value,
)
from diffiq.ingestion.excel_parts import SupportingParts, flag, uint
from diffiq.ingestion.excel_xml import excel_limit
from diffiq.services.ingestion_contracts import ExcelIngestionLimits, FormulaMode

_CACHE_GUIDANCE = "Recalculate and save the workbook, then upload it again, or choose formula text."
_UNSUPPORTED = (
    "The formula representation cannot be read reliably. Correct or replace the workbook."
)

_TABLE_INPUT = re.compile(r"\$?([A-Z]{1,3})\$?([1-9][0-9]{0,6})")


def _valid_input(ref: str) -> bool:
    match = _TABLE_INPUT.fullmatch(ref)
    return bool(
        match and column_index_from_string(match[1]) <= 16_384 and int(match[2]) <= 1_048_576
    )


@dataclass(frozen=True, slots=True)
class _Formula:
    anchor: Coordinate
    kind: str
    span: CellRange | None
    expression: str | None
    attributes: tuple[tuple[str, str], ...]
    metadata: str | None


class FormulaCatalog:
    def __init__(self, limits: ExcelIngestionLimits) -> None:
        self._limits = limits
        self._shared: dict[int, _Formula] = {}
        self._ranges: RangeIndex[_Formula] = RangeIndex(limits.formula_range_cells)
        self._range_list: list[_Formula] = []
        self._explicit = 0
        self._range_cells = 0

    def add(self, cell: ExcelCell, formula: ET.Element) -> int:
        self._explicit += 1
        if self._explicit > self._limits.formula_cells:
            raise excel_limit("formula count")
        if len(formula) or len(formula.text or "") > self._limits.formula_characters:
            raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, cell.coordinate)

        kind = formula.get("t", "normal")
        reference = formula.get("ref")
        if not reference or kind not in ("shared", "array", "dataTable"):
            return cell.coordinate.row
        span = cell_range(reference, self._limits)
        if kind == "shared":
            index = uint(formula.get("si", ""))
            if index in self._shared or not span.contains(cell.coordinate):
                raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, cell.coordinate)
        elif cell.coordinate != span.first:
            raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, cell.coordinate)

        group = _Formula(
            cell.coordinate,
            kind,
            span,
            formula.text,
            tuple(sorted(formula.attrib.items())),
            cell.element.get("cm"),
        )
        if kind == "shared":
            self._shared[index] = group
            return cell.coordinate.row
        self._range_cells += (span.last.row - span.first.row + 1) * (
            span.last.column - span.first.column + 1
        )
        if self._range_cells > self._limits.formula_range_cells:
            raise excel_limit("formula range")
        self._range_list.append(group)
        self._ranges.add(span, group)
        return span.last.row

    def seal(self) -> None:
        self._ranges.seal()

    def expected_members(self, first: int, last: int) -> dict[Coordinate, _Formula]:
        members = {}
        for group in self._range_list:
            assert group.span is not None
            span = group.span
            for row in range(max(first, span.first.row), min(last, span.last.row) + 1):
                for column in range(span.first.column, span.last.column + 1):
                    location = Coordinate(row, column)
                    if location != group.anchor:
                        members[location] = group
        return members

    def read(
        self, cell: ExcelCell, parts: SupportingParts, mode: FormulaMode
    ) -> tuple[CellValue | None, ExcelFormula | None]:
        formula = cell.child("f")
        group = self._ranges.get(cell.coordinate)
        if formula is None and group is None:
            if cell.element.get("cm") or cell.element.get("vm"):
                raise cell_failure("EXCEL_CELL_METADATA_UNSUPPORTED", _UNSUPPORTED, cell.coordinate)
            return stored_value(cell, parts, self._limits), None

        if cell.stored_type == "inlineStr" or cell.child("is") is not None:
            raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, cell.coordinate)
        anchor, kind, ref, expression, attributes = self._describe(cell, formula, group, parts)
        is_member = formula is None
        value, state, raw = self._cache(cell, parts, mode, is_member)
        if mode is FormulaMode.FORMULA_TEXT and not is_member:
            if expression is None:
                raise cell_failure(
                    "EXCEL_FORMULA_UNSUPPORTED",
                    "This what-if table has no stored cell expression. Select cached values or replace the workbook.",
                    cell.coordinate,
                )
            if value is None or value.kind is not ValueKind.EXCEL_ERROR:
                value = CellValue(
                    ValueKind.FORMULA_TEXT,
                    cell.stored_type,
                    expression,
                    expression,
                    None,
                    cell.style_id,
                )
        return value, ExcelFormula(
            cell.coordinate.ref,
            kind,
            anchor.ref,
            ref,
            expression,
            state,
            attributes,
            cell.stored_type,
            raw,
        )

    def _describe(
        self,
        cell: ExcelCell,
        formula: ET.Element | None,
        group: _Formula | None,
        parts: SupportingParts,
    ) -> tuple[Coordinate, str, str | None, str | None, tuple[tuple[str, str], ...]]:
        location = cell.coordinate
        if cell.element.get("vm"):
            raise cell_failure("EXCEL_CELL_METADATA_UNSUPPORTED", _UNSUPPORTED, location)
        if group is not None:
            kind = self._range_kind(group, parts, location)
            ref = group.span.ref if group.span else None
            if formula is None:
                if group.anchor == location or cell.element.get("cm"):
                    raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, location)
                return group.anchor, kind + "_member", ref, None, ()
            if group.anchor != location:
                raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, location)
            return location, kind, ref, _as_expression(group.expression), group.attributes
        assert formula is not None
        if cell.element.get("cm"):
            raise cell_failure("EXCEL_CELL_METADATA_UNSUPPORTED", _UNSUPPORTED, location)
        kind = formula.get("t", "normal")
        attributes = tuple(sorted(formula.attrib.items()))
        if kind == "normal" and _as_expression(formula.text):
            if formula.get("ref") is None and formula.get("si") is None:
                return location, kind, None, _as_expression(formula.text), attributes
        elif kind == "shared":
            return self._shared_description(location, formula, attributes)
        raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, location)

    def _shared_description(
        self, location: Coordinate, formula: ET.Element, attributes: tuple[tuple[str, str], ...]
    ) -> tuple[Coordinate, str, str, str, tuple[tuple[str, str], ...]]:
        group = self._shared.get(uint(formula.get("si", "")))
        master = _as_expression(group.expression) if group else None
        if group is None or group.span is None or not group.span.contains(location) or not master:
            raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, location)
        if location == group.anchor:
            return location, "shared", group.span.ref, master, attributes
        if formula.text or formula.get("ref"):
            raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, location)
        try:
            expression = Translator(master, origin=group.anchor.ref).translate_formula(location.ref)
        except (TokenizerError, TranslatorError, ValueError):
            raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, location) from None
        return group.anchor, "shared_member", group.span.ref, expression, attributes

    @staticmethod
    def _range_kind(group: _Formula, parts: SupportingParts, location: Coordinate) -> str:
        if group.kind == "array" and _as_expression(group.expression):
            if group.metadata is None:
                return "array"
            if uint(group.metadata) in parts.dynamic_metadata_indices:
                return "spill"
        if group.kind == "dataTable" and not group.expression and group.metadata is None:
            attributes = dict(group.attributes)
            two_inputs = flag(attributes.get("dt2D", "0"))
            deleted = flag(attributes.get("del1", "0")) or flag(attributes.get("del2", "0"))
            if (
                not deleted
                and _valid_input(attributes.get("r1", ""))
                and (not two_inputs or _valid_input(attributes.get("r2", "")))
            ):
                return "data_table"
        raise cell_failure("EXCEL_FORMULA_UNSUPPORTED", _UNSUPPORTED, location)

    def _cache(
        self, cell: ExcelCell, parts: SupportingParts, mode: FormulaMode, is_member: bool
    ) -> tuple[CellValue | None, str, str | None]:
        stored = cell.child("v")
        raw = (stored.text or "") if stored is not None else None
        if stored is None:
            if mode is FormulaMode.CACHED_VALUES:
                raise cell_failure("MISSING_FORMULA_CACHE", _CACHE_GUIDANCE, cell.coordinate)
            return None, "missing", None
        if raw == "" and cell.stored_type != "str":
            if mode is FormulaMode.CACHED_VALUES or is_member:
                raise cell_failure("INDETERMINATE_FORMULA_CACHE", _CACHE_GUIDANCE, cell.coordinate)
            return None, "indeterminate", raw
        try:
            value = stored_value(cell, parts, self._limits)
        except (BadZipFile, ValueError, IndexError):
            # Expression reads only require the cache payload for range members
            # and for the independent typed-error policy.
            if mode is FormulaMode.FORMULA_TEXT and not is_member and cell.stored_type != "e":
                return None, "indeterminate", raw
            raise cell_failure(
                "INDETERMINATE_FORMULA_CACHE", _CACHE_GUIDANCE, cell.coordinate
            ) from None
        return value, "present", raw


def _as_expression(expression: str | None) -> str | None:
    if expression is None or not expression.strip() or expression.strip() == "=":
        return None
    return expression if expression.startswith("=") else "=" + expression
