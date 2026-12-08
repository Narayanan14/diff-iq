"""Immutable Excel evidence associated with a version of the original data."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ExcelStyle:
    number_format_id: int
    number_format: str | None


@dataclass(frozen=True, slots=True)
class ExcelFormula:
    cell: str
    kind: str
    anchor: str
    range_ref: str | None
    expression: str | None
    cache_state: str
    attributes: tuple[tuple[str, str], ...] = ()
    cache_type: str | None = None
    cache_lexical: str | None = None


@dataclass(frozen=True, slots=True)
class ExcelEvidence:
    epoch: str
    namespace: str
    styles: tuple[ExcelStyle, ...]
    merged_ranges: tuple[str, ...]
    formulas: tuple[ExcelFormula, ...]
