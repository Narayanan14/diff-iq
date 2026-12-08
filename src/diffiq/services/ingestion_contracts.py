"""Immutable format-specific settings and resource limits for ingestion."""

from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, PositiveInt

from diffiq.domain.dataset import Diagnostic
from diffiq.domain.excel_evidence import ExcelEvidence

COMMON_DELIMITERS = (",", "\t", "|", ";")


class Encoding(StrEnum):
    UTF8 = "utf-8"
    UTF8_BOM = "utf-8-sig"
    UTF16_LE = "utf-16-le"
    UTF16_BE = "utf-16-be"
    UTF32_LE = "utf-32-le"
    UTF32_BE = "utf-32-be"
    WINDOWS_1252 = "cp1252"
    ISO_8859_1 = "iso8859-1"
    ASCII = "ascii"


class DelimiterMethod(StrEnum):
    AUTOMATIC = "automatic"
    MANUAL = "manual"


@dataclass(frozen=True, slots=True)
class DelimitedSettings:
    encoding: Encoding | None = None
    delimiter_method: DelimiterMethod = DelimiterMethod.AUTOMATIC
    # A manual None represents a single-column file.
    delimiter: str | None = None
    quote: str | None = '"'
    escape: str | None = None
    double_quote: bool = True
    header_row: int | None = 1
    footer_rows: int = 0
    ignore_empty_rows: bool = True


@dataclass(frozen=True, slots=True)
class EffectiveDelimitedSettings:
    requested: DelimitedSettings
    encoding: Encoding
    byte_order_mark: Encoding | None
    delimiter: str | None
    detected_delimiter: str | None
    detection_reliable: bool

    @property
    def delimiter_method(self) -> DelimiterMethod:
        return self.requested.delimiter_method


class FormulaMode(StrEnum):
    CACHED_VALUES = "cached_values"
    FORMULA_TEXT = "formula_text"


class ExcelErrorPolicy(StrEnum):
    REJECT = "reject"
    PRESERVE = "preserve"


@dataclass(frozen=True, slots=True)
class ExcelSettings:
    header_row: int | None = 1
    footer_rows: int = 0
    ignore_empty_rows: bool = True
    formula_mode: FormulaMode = FormulaMode.CACHED_VALUES
    errors: ExcelErrorPolicy = ExcelErrorPolicy.REJECT


@dataclass(frozen=True, slots=True)
class EffectiveExcelSettings:
    requested: ExcelSettings
    evidence: ExcelEvidence


class ExcelIngestionLimits(BaseModel):
    """Provisional bounds for actual XML work and materialized output."""

    model_config = ConfigDict(frozen=True)

    row_coordinate: PositiveInt = 500_000
    column_coordinate: PositiveInt = 200
    scanned_cells: PositiveInt = 1_000_000
    output_cells: PositiveInt = 2_000_000
    xml_nodes: PositiveInt = 5_000_000
    xml_depth: PositiveInt = 64
    worksheet_bytes: PositiveInt = 64 * 1024 * 1024
    support_part_bytes: PositiveInt = 16 * 1024 * 1024
    field_characters: PositiveInt = 1_048_576
    formula_characters: PositiveInt = 8192
    shared_strings: PositiveInt = 250_000
    shared_string_characters: PositiveInt = 8_000_000
    styles: PositiveInt = 8192
    formula_cells: PositiveInt = 100_000
    formula_range_cells: PositiveInt = 200_000
    merge_ranges: PositiveInt = 10_000
    batch_rows: PositiveInt = 1024
    batch_characters: PositiveInt = 2_097_152
    output_characters: PositiveInt = 32_000_000


class IngestionLimits(BaseModel):
    """Provisional engineering bounds. All limits apply together."""

    model_config = ConfigDict(frozen=True)

    rows: PositiveInt = 500_000
    columns: PositiveInt = 200
    cells: PositiveInt = 10_000_000
    field_characters: PositiveInt = 1_048_576
    record_characters: PositiveInt = 4_194_304
    scan_records: PositiveInt = 1_000_000
    scan_cells: PositiveInt = 20_000_000
    footer_characters: PositiveInt = 4_194_304
    footer_cells: PositiveInt = 200_000
    batch_rows: PositiveInt = 2048
    batch_characters: PositiveInt = 2_097_152
    detection_characters: PositiveInt = 65_536
    detection_records: PositiveInt = 32
    decode_chunk_bytes: PositiveInt = 65_536


class IngestionError(ValueError):
    """A controlled failure that can be rendered in the owning session."""

    def __init__(self, diagnostic: Diagnostic) -> None:
        super().__init__(diagnostic.message)
        self.diagnostic = diagnostic
