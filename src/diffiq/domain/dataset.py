"""Version-scoped original values and lineage."""

from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID

import polars as pl

from diffiq.domain.sources import Side, SourceFormat


class ValueKind(StrEnum):
    NULL = "null"
    TEXT = "text"
    INTEGER = "integer"
    DECIMAL = "decimal"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    TIME = "time"
    DURATION = "duration"
    FORMULA_TEXT = "formula_text"
    EXCEL_ERROR = "excel_error"


@dataclass(frozen=True, slots=True)
class ColumnDescriptor:
    internal_id: str
    position: int
    label: str
    generated: bool
    # None means there is no single known value kind for this column.
    kind: ValueKind | None
    original_label: str | None = None


@dataclass(frozen=True, slots=True)
class DatasetIdentity:
    version: UUID
    side: Side
    source_format: SourceFormat
    upload_handle: str
    sha256: str
    original_filename: str = field(repr=False)
    size_bytes: int
    selection_revision: int
    applied_revision: int
    worksheet: str | None
    worksheet_revision: int = 0


@dataclass(frozen=True, slots=True)
class RecordLocation:
    record: int | None = None
    line_start: int | None = None
    line_end: int | None = None
    worksheet_row: int | None = None
    cell: str | None = None


@dataclass(frozen=True, slots=True)
class Diagnostic:
    code: str
    message: str
    location: RecordLocation | None = None
    expected_fields: int | None = None
    actual_fields: int | None = None
    side: Side | None = None
    worksheet: str | None = None


@dataclass(frozen=True, slots=True, init=False, eq=False)
class Dataset[Options]:
    identity: DatasetIdentity
    effective_settings: Options
    columns: tuple[ColumnDescriptor, ...]
    warnings: tuple[Diagnostic, ...]
    _values: pl.DataFrame
    _lineage: pl.DataFrame

    def __init__(
        self,
        identity: DatasetIdentity,
        effective_settings: Options,
        columns: tuple[ColumnDescriptor, ...],
        values: pl.DataFrame,
        lineage: pl.DataFrame,
        warnings: tuple[Diagnostic, ...] = (),
    ) -> None:
        if values.columns != [column.internal_id for column in columns]:
            raise ValueError("Original values must align with the ordered column identities.")
        if lineage.height != values.height:
            raise ValueError("Lineage must contain one entry for each original record.")
        object.__setattr__(self, "identity", identity)
        object.__setattr__(self, "effective_settings", effective_settings)
        object.__setattr__(self, "columns", columns)
        object.__setattr__(self, "warnings", warnings)
        object.__setattr__(self, "_values", values.clone())
        object.__setattr__(self, "_lineage", lineage.clone())

    @property
    def values(self) -> pl.DataFrame:
        return self._values.clone()

    @property
    def lineage(self) -> pl.DataFrame:
        return self._lineage.clone()

    @property
    def row_count(self) -> int:
        return self._values.height

    @property
    def column_count(self) -> int:
        return len(self.columns)
