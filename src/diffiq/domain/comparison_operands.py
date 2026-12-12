"""Shared semantic values for R10 and future explicit R11 comparison stages."""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from fractions import Fraction

import polars as pl

from diffiq.domain.comparison_rules import MICROS_PER_DAY
from diffiq.domain.dataset import ValueKind
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.normalization import EffectiveRule
from diffiq.domain.normalization_prepare import CellState, PreparedDataset
from diffiq.domain.profiling import OriginalValue, original_equality_keys, original_value


class Domain(StrEnum):
    NUMBER = "number"
    DATE = "date"
    LOCAL = "local"
    INSTANT = "instant"
    TEXT = "text"
    FORMULA = "formula_text"
    BOOLEAN = "boolean"
    TIME = "time"
    DURATION = "duration"
    EXCEL_LEAP_DAY = "excel_leap_day"
    NULL = "null"


TEMPORAL = frozenset((Domain.DATE, Domain.LOCAL, Domain.INSTANT))


@dataclass(frozen=True, slots=True)
class SemanticValue:
    domain: Domain
    value: Fraction | str | bool


@dataclass(frozen=True, slots=True)
class ComparisonOperand:
    column: ColumnBinding
    record_id: int
    original: OriginalValue | None
    original_semantics: SemanticValue | None
    normalized: SemanticValue | None
    state: CellState
    reason: str | None = None
    normalization: EffectiveRule | None = None
    prepared_value: str | None = None

    @property
    def failed(self) -> bool:
        return self.state in (CellState.EXCEL_ERROR, CellState.FAILED)


def _datetime_micros(value: datetime) -> Fraction:
    return Fraction(
        value.toordinal() * MICROS_PER_DAY
        + (value.hour * 3600 + value.minute * 60 + value.second) * 1_000_000
        + value.microsecond
    )


def _exact_number(raw: str) -> Fraction:
    if len(raw) > 400:
        raise ValueError("The native number exceeds the comparison work limit.")
    number = Decimal(raw)
    exponent = number.as_tuple().exponent
    if not isinstance(exponent, int) or abs(exponent) > 400:
        raise ValueError("The native number exceeds the comparison work limit.")
    return Fraction(number)


def _native_temporal(key: str) -> SemanticValue:
    kind, mode, encoded = key.split(":", 2)
    serial = Fraction(encoded)
    if kind in ("time", "duration"):
        # TIME and DURATION have exact equality only.
        return SemanticValue(Domain(kind), serial)
    if mode == "offset":
        origin = date(1970, 1, 1).toordinal()
        return SemanticValue(Domain.INSTANT, (serial + origin) * MICROS_PER_DAY)
    if 60 <= serial < 61:
        return SemanticValue(Domain.EXCEL_LEAP_DAY, serial)
    ordinal = serial + date(1899, 12, 31).toordinal() - (1 if serial >= 61 else 0)
    if kind == "date" and ordinal.denominator == 1:
        return SemanticValue(Domain.DATE, ordinal)
    return SemanticValue(Domain.LOCAL, ordinal * MICROS_PER_DAY)


def _prepared_value(key: str) -> SemanticValue:
    kind, _, value = key.partition(":")
    domain = Domain(kind)
    if domain is Domain.NUMBER:
        return SemanticValue(domain, _exact_number(value))
    if domain is Domain.DATE:
        return SemanticValue(domain, Fraction(date.fromisoformat(value).toordinal()))
    if domain in (Domain.LOCAL, Domain.INSTANT):
        stamp = datetime.fromisoformat(value)
        return SemanticValue(
            domain, _datetime_micros(stamp.astimezone(UTC) if domain is Domain.INSTANT else stamp)
        )
    return SemanticValue(domain, value == "true" if domain is Domain.BOOLEAN else value)


def operand_at[Options](
    prepared: PreparedDataset[Options],
    column: ColumnBinding,
    row: int,
    *,
    epoch: str,
) -> ComparisonOperand:
    """Adapt an explicitly selected original position from a pinned prepared dataset."""
    dataset = prepared.dataset
    if column.version != prepared.version or not 0 <= row < dataset.row_count:
        raise ValueError("Select a current comparison column and original row.")
    series = dataset.values[column.internal_id].slice(row, 1)
    raw = original_value(series[0])
    selected = prepared.column(column.internal_id)
    cell = selected.cells.row(row, named=True) if selected else None
    identity = None
    if raw is None:
        state = CellState.ORIGINAL_NULL
    elif raw.kind is ValueKind.EXCEL_ERROR:
        state = CellState.EXCEL_ERROR
    else:
        state = CellState.ORIGINAL
        # A failed conversion does not require coercing the invalid original for equality.
        if cell is None or cell["state"] != CellState.FAILED:
            if raw.kind in (ValueKind.INTEGER, ValueKind.DECIMAL):
                identity = SemanticValue(Domain.NUMBER, _exact_number(str(raw.value)))
            elif raw.kind in (
                ValueKind.DATE,
                ValueKind.DATETIME,
                ValueKind.TIME,
                ValueKind.DURATION,
            ):
                key = original_equality_keys(series, epoch, shared_calendar=True)[0]
                identity = _native_temporal(key)
            else:
                identity = SemanticValue(Domain(raw.kind), raw.value)
    if cell is not None:
        state = CellState(cell["state"])
    normalized = (
        _prepared_value(cell["key"]) if cell is not None and cell["key"] is not None else identity
    )
    if state is CellState.NORMALIZED_NULL:
        normalized = None
    return ComparisonOperand(
        column,
        int(dataset.lineage["record_id"][row]),
        raw,
        identity,
        normalized,
        state,
        cell["reason"]
        if cell is not None
        else state.value
        if state is CellState.EXCEL_ERROR
        else None,
        selected.rule if selected else None,
        str(cell["value"])
        if cell is not None and cell["value"] is not None
        else (str(raw.value) if raw is not None and normalized is not None else None),
    )


def _encoded(value: SemanticValue) -> str:
    payload = str(value.value).lower() if isinstance(value.value, bool) else str(value.value)
    return f"{value.domain}:{payload}"


def _encoded_original(key: str) -> str:
    kind, _, value = key.partition(":")
    if kind == Domain.NUMBER:
        return _encoded(SemanticValue(Domain.NUMBER, _exact_number(value)))
    if kind in (ValueKind.DATE, ValueKind.DATETIME, ValueKind.TIME, ValueKind.DURATION):
        return _encoded(_native_temporal(key))
    return key


def semantic_column[Options](
    prepared: PreparedDataset[Options], column: ColumnBinding, epoch: str
) -> pl.DataFrame:
    """Project lossless typed equality tokens for a column in original-record order."""
    if column.version != prepared.version:
        raise ValueError("Comparison operands require the pinned column version.")
    raw = prepared.dataset.values[column.internal_id]
    selected = prepared.column(column.internal_id)
    if selected is None:
        raise ValueError("Semantic projection requires active preparation evidence.")
    cells = selected.cells
    # Failed native operands retain raw provenance but have no semantic equality token.
    if CellState.FAILED in cells["state"]:
        raw = raw.zip_with(cells["state"] != CellState.FAILED, pl.Series([None], dtype=raw.dtype))
    original = original_equality_keys(raw, epoch, shared_calendar=True)
    if raw.dtype != pl.String:
        original = original.map_elements(_encoded_original, return_dtype=pl.String)
    if not selected.rule.changes_values:
        # Original equality already excludes nulls and Excel errors. With no
        # transformation, both token columns can share the same buffer.
        return pl.DataFrame(
            [original.alias("original"), original.alias("normalized"), cells["state"]]
        )
    normalized = cells["key"].map_elements(
        lambda key: _encoded(_prepared_value(key)), return_dtype=pl.String
    )
    return cells.select(
        original.alias("original"),
        pl.when(pl.col("state").is_in([CellState.ORIGINAL, CellState.PREPARED]))
        .then(pl.coalesce(normalized, original))
        .otherwise(None)
        .alias("normalized"),
        "state",
    )


def decode_semantic(token: str | None) -> SemanticValue | None:
    if token is None:
        return None
    prefix, _, payload = token.partition(":")
    domain = Domain(prefix)
    if domain in TEMPORAL or domain in (
        Domain.NUMBER,
        Domain.TIME,
        Domain.DURATION,
        Domain.EXCEL_LEAP_DAY,
    ):
        return SemanticValue(domain, Fraction(payload))
    return SemanticValue(domain, payload == "true" if domain is Domain.BOOLEAN else payload)


def semantic_operand(
    column: ColumnBinding,
    record_id: int,
    original: str | None,
    normalized: str | None,
    state: str,
) -> ComparisonOperand:
    """Adapt tokens for outcome evaluation without fetching raw display evidence."""
    return ComparisonOperand(
        column,
        record_id,
        None,
        decode_semantic(original),
        decode_semantic(normalized),
        CellState(state),
    )
