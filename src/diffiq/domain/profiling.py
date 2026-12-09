"""Exact, read-only R03 statistics over the original dataset."""

import re
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from fractions import Fraction
from typing import cast
from uuid import UUID

import polars as pl

from diffiq.domain.dataset import ColumnDescriptor, Dataset, ValueKind
from diffiq.domain.schema_inference import TypeEvidence, infer_column

_NUMERIC = (ValueKind.INTEGER, ValueKind.DECIMAL)
_TEMPORAL = (ValueKind.DATE, ValueKind.DATETIME, ValueKind.TIME, ValueKind.DURATION)
_TEMPORAL_FRACTION = re.compile(r"(?:^|[Tt])\d{2}:\d{2}:\d{2}([.,][0-9]+)")


class ProfileLimitError(ValueError):
    """Exact statistics would exceed the configured work budget."""


@dataclass(frozen=True, slots=True)
class OriginalValue:
    kind: ValueKind
    value: str | bool


@dataclass(frozen=True, slots=True)
class ColumnProfile:
    column: ColumnDescriptor
    inferred: TypeEvidence
    null_count: int
    null_percentage: float | None
    error_count: int
    error_percentage: float | None
    distinct_count: int
    distinct_percentage: float | None
    minimum: OriginalValue | None
    maximum: OriginalValue | None
    shortest: int | None
    longest: int | None
    samples: tuple[OriginalValue, ...]


@dataclass(frozen=True, slots=True)
class DatasetProfile:
    version: UUID
    row_count: int
    duplicate_count: int
    error_row_count: int
    columns: tuple[ColumnProfile, ...]


def original_value(value: object) -> OriginalValue | None:
    if value is None:
        return None
    if isinstance(value, str):
        return OriginalValue(ValueKind.TEXT, value)
    if not isinstance(value, dict):
        raise TypeError("Unsupported original value representation.")
    kind = ValueKind(value["kind"])
    if kind is ValueKind.NULL:
        return None
    if kind is ValueKind.BOOLEAN:
        return OriginalValue(kind, bool(value["boolean"]))
    payload = (
        value["text"] if kind in (ValueKind.TEXT, ValueKind.FORMULA_TEXT) else value["lexical"]
    )
    if not isinstance(payload, str):
        raise ValueError("Original value is missing its payload.")
    return OriginalValue(kind, payload)


def _decimal_key(raw: str) -> str:
    number = Decimal(raw)
    if not number:
        return "0"
    sign, digits, exponent = number.as_tuple()
    if not isinstance(exponent, int):
        raise ValueError("Unsupported non-finite numeric value.")
    end = len(digits)
    while digits[end - 1] == 0:
        end -= 1
    return str(Decimal((sign, digits[:end], exponent + len(digits) - end)))


def _iso_serial(kind: ValueKind, raw: str, epoch: str) -> tuple[str, Fraction]:
    mode = "local"
    days = 0
    seconds = Fraction()
    if kind is ValueKind.DATE:
        day = date.fromisoformat(raw)
    else:
        # Preserve fractional precision beyond the standard library's microseconds.
        match = _TEMPORAL_FRACTION.search(raw)
        if match is not None:
            digits = match[1][1:]
            if len(digits) > 100:
                raise ProfileLimitError
            seconds = Fraction(int(digits), 10 ** len(digits))
            raw = raw[: match.start(1)] + raw[match.end(1) :]
        if kind is ValueKind.TIME:
            clock = time.fromisoformat(raw)
            day = None
        else:
            stamp = datetime.fromisoformat(raw)
            day, clock = stamp.date(), stamp.timetz()
        seconds += clock.hour * 3600 + clock.minute * 60 + clock.second
        seconds += Fraction(clock.microsecond, 1_000_000)
        offset = clock.utcoffset()
        if offset is not None:
            mode = "offset"
            seconds -= offset.days * 86400 + offset.seconds
            seconds -= Fraction(offset.microseconds, 1_000_000)
    if day is not None and mode == "offset":
        # Explicit offsets use the Gregorian timeline independently of Excel's serial calendar.
        days = (day - date(1970, 1, 1)).days
    elif day is not None:
        base = date(1904, 1, 1) if epoch == "1904" else date(1899, 12, 31)
        days = (day - base).days
        if epoch == "1900" and day >= date(1900, 3, 1):
            days += 1  # Excel reserves serial 60 for its fictitious leap day.
    return mode, days + seconds / 86400


def _temporal_key(
    kind: ValueKind, stored_type: str, raw: str, epoch: str, *, shared_calendar: bool
) -> str:
    if stored_type == "d":
        mode, serial = _iso_serial(kind, raw, epoch)
    else:
        number = Decimal(raw)
        exponent = number.as_tuple().exponent
        if not isinstance(exponent, int) or abs(exponent) > 400 or len(raw) > 400:
            raise ProfileLimitError
        mode, serial = "local", Fraction(number)
    if shared_calendar and mode == "local" and kind in (ValueKind.DATE, ValueKind.DATETIME):
        # Compare temporal values from both Excel calendars without rounding.
        if epoch == "1904":
            serial += (date(1904, 1, 1) - date(1899, 12, 31)).days
            if serial >= 60:
                serial += 1
    return f"{kind}:{mode}:{serial}"


def original_equality_keys(
    values: pl.Series, epoch: str, *, shared_calendar: bool = False
) -> pl.Series:
    """Encode genuine original equality while retaining text and native kind distinctions."""
    if values.dtype == pl.String:
        return (
            (pl.lit("text:") + pl.col(values.name))
            .alias(values.name)
            .pipe(lambda expr: values.to_frame().select(expr).to_series())
        )
    cell = pl.col(values.name)
    kind = cell.struct.field("kind")
    raw = cell.struct.field("lexical")

    def special(value: dict[str, str]) -> str:
        value_kind = ValueKind(value["kind"])
        if value_kind in _NUMERIC:
            return f"number:{_decimal_key(value['raw'])}"
        return _temporal_key(
            value_kind, value["stored_type"], value["raw"], epoch, shared_calendar=shared_calendar
        )

    # Mask other kinds before invoking the exact numeric/temporal conversion.
    special_key = (
        pl.when(kind.is_in([*_NUMERIC, *_TEMPORAL]))
        .then(pl.struct(kind.alias("kind"), cell.struct.field("stored_type"), raw.alias("raw")))
        .otherwise(None)
        .map_elements(special, return_dtype=pl.String)
    )
    key = (
        pl.when(kind.is_in([ValueKind.TEXT, ValueKind.FORMULA_TEXT]))
        .then(kind + pl.lit(":") + cell.struct.field("text"))
        .when(kind == ValueKind.BOOLEAN)
        .then(pl.lit("boolean:") + cell.struct.field("boolean").cast(pl.String))
        .otherwise(special_key)
        .alias(values.name)
    )
    return values.to_frame().select(key).to_series()


def _percentage(count: int, population: int) -> float | None:
    return 100 * count / population if population else None


def _bounds(
    values: pl.Series, keys: pl.Series, kind: ValueKind | None
) -> tuple[OriginalValue | None, OriginalValue | None]:
    if kind not in (*_NUMERIC, *_TEMPORAL):
        return None, None
    temporal_mode = None
    low: Decimal | Fraction | None = None
    high: Decimal | Fraction | None = None
    low_row = high_row = 0
    for row, key in enumerate(keys):
        if key is None:
            continue
        order: Decimal | Fraction
        if kind in _TEMPORAL:
            _, mode, serial = key.split(":", 2)
            if temporal_mode is not None and temporal_mode != mode:
                return None, None
            temporal_mode = mode
            order = Fraction(serial)
        else:
            order = Decimal(key.removeprefix("number:"))
        if low is None or order < low:
            low, low_row = order, row
        if high is None or order > high:
            high, high_row = order, row
    return (
        original_value(values[low_row]) if low is not None else None,
        original_value(values[high_row]) if high is not None else None,
    )


def _column_profile(
    descriptor: ColumnDescriptor,
    values: pl.Series,
    keys: pl.Series,
    errors: pl.Series,
    sample_count: int,
    sample_characters: int,
) -> ColumnProfile:
    inferred = infer_column(values)
    missing = keys.null_count()
    error_count = int(errors.sum())
    nulls = missing - error_count
    eligible = keys.len() - missing
    distinct = keys.n_unique() - int(missing > 0)
    low, high = _bounds(values, keys, inferred.kind)
    if values.dtype == pl.String:
        text = values if inferred.kind is ValueKind.TEXT else values.clear()
    else:
        cell = pl.col(values.name)
        text = (
            values.to_frame()
            .select(
                pl.when(cell.struct.field("kind") == ValueKind.TEXT).then(cell.struct.field("text"))
            )
            .to_series()
        )
    lengths = text.str.len_chars()
    samples = tuple(
        item
        for index in keys.is_not_null().arg_true().head(sample_count)
        if (item := original_value(values[index])) is not None
        and (not isinstance(item.value, str) or len(item.value) <= sample_characters)
    )
    return ColumnProfile(
        descriptor,
        inferred,
        nulls,
        _percentage(nulls, values.len()),
        error_count,
        _percentage(error_count, values.len()),
        distinct,
        _percentage(distinct, eligible),
        low,
        high,
        cast(int | None, lengths.min()),
        cast(int | None, lengths.max()),
        samples,
    )


def profile_dataset[Options](
    dataset: Dataset[Options],
    *,
    epoch: str,
    work_bytes: int,
    sample_count: int = 5,
    sample_characters: int = 256,
) -> DatasetProfile:
    values = dataset.values
    rows, width = values.shape
    # Reserve space for projection buffers, masks, hash tables and temporary aggregates.
    estimate = 4 * values.estimated_size() + rows * (48 * width + 128)
    if estimate > work_bytes:
        raise ProfileLimitError
    columns: list[ColumnProfile] = []
    keys: list[pl.Series] = []
    error_rows = pl.repeat(False, rows, dtype=pl.Boolean, eager=True)
    for descriptor in dataset.columns:
        column = values[descriptor.internal_id]
        if column.dtype == pl.String:
            errors = pl.repeat(False, rows, dtype=pl.Boolean, eager=True)
            key = column
        else:
            kinds = column.struct.field("kind")
            errors = (kinds == ValueKind.EXCEL_ERROR).fill_null(False)
            # Exact serial fractions can expand scientific notation. Reserve their
            # maximum projected width before materializing the candidate keys.
            temporal = int(kinds.is_in(list(_TEMPORAL)).sum())
            if estimate + temporal * 5_000 > work_bytes:
                raise ProfileLimitError
            key = original_equality_keys(column, epoch)
            estimate += 3 * key.estimated_size()
            if estimate > work_bytes:
                raise ProfileLimitError
            error_rows |= errors
        keys.append(key)
        columns.append(
            _column_profile(descriptor, column, key, errors, sample_count, sample_characters)
        )
    error_count = int(error_rows.sum())
    eligible_count = rows - error_count
    duplicates = 0
    if eligible_count and keys:
        eligible_rows = pl.DataFrame(keys).filter(~error_rows)
        duplicates = eligible_count - eligible_rows.n_unique()
    return DatasetProfile(dataset.identity.version, rows, duplicates, error_count, tuple(columns))
