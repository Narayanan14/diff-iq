"""Ordered key choices and exact diagnostics over pinned original values."""

from dataclasses import dataclass
from enum import StrEnum

import polars as pl

from diffiq.domain.dataset import ValueKind
from diffiq.domain.mapping import ColumnPair
from diffiq.domain.profiling import original_equality_keys


class InvalidKeyPolicy(StrEnum):
    EXCLUDE = "Exclude and report"
    STRICT = "Strict"


@dataclass(frozen=True, slots=True)
class KeySettings:
    pairs: tuple[ColumnPair, ...] = ()
    invalid_policy: InvalidKeyPolicy = InvalidKeyPolicy.EXCLUDE


@dataclass(frozen=True, slots=True)
class OriginalKeySide:
    total: int
    null_bearing: int
    excel_error_bearing: int
    invalid: int
    eligible: int
    distinct: int
    singletons: int
    duplicate_groups: int
    duplicate_records: int
    excess: int

    @property
    def distinct_percentage(self) -> float | None:
        return 100 * self.distinct / self.eligible if self.eligible else None

    @property
    def singleton_percentage(self) -> float | None:
        return 100 * self.singletons / self.eligible if self.eligible else None


@dataclass(frozen=True, slots=True)
class OriginalKeyDiagnostics:
    source: OriginalKeySide
    target: OriginalKeySide
    common: int
    source_only: int
    target_only: int


@dataclass(frozen=True, slots=True)
class KeyColumn:
    values: pl.Series
    errors: pl.Series


def project_key_column(values: pl.Series, epoch: str, *, shared_calendar: bool = True) -> KeyColumn:
    keys = original_equality_keys(values, epoch, shared_calendar=shared_calendar)
    if values.dtype == pl.String:
        errors = pl.repeat(False, len(values), dtype=pl.Boolean, eager=True)
    else:
        errors = (values.struct.field("kind") == ValueKind.EXCEL_ERROR).fill_null(False)
    return KeyColumn(keys, errors)


def _original_groups(columns: tuple[KeyColumn, ...]) -> tuple[OriginalKeySide, pl.DataFrame]:
    names = [f"component_{index}" for index in range(len(columns))]
    frame = pl.DataFrame(
        [column.values.rename(name) for name, column in zip(names, columns, strict=True)]
    )
    errors = pl.DataFrame(
        [column.errors.rename(name) for name, column in zip(names, columns, strict=True)]
    )
    row_errors = errors.select(pl.any_horizontal(pl.all())).to_series()
    row_nulls = (
        frame.with_columns((pl.col(name).is_null() & ~errors[name]).alias(name) for name in names)
        .select(pl.any_horizontal(pl.all()))
        .to_series()
    )
    invalid = row_errors | row_nulls
    groups = frame.filter(~invalid).group_by(names).len(name="occurrences")
    duplicate = groups.filter(pl.col("occurrences") > 1)
    duplicate_records = int(duplicate["occurrences"].sum())
    invalid_count = int(invalid.sum())
    return (
        OriginalKeySide(
            frame.height,
            int(row_nulls.sum()),
            int(row_errors.sum()),
            invalid_count,
            frame.height - invalid_count,
            groups.height,
            groups.height - duplicate.height,
            duplicate.height,
            duplicate_records,
            duplicate_records - duplicate.height,
        ),
        groups.select(names),
    )


def compare_original_keys(
    source: tuple[KeyColumn, ...], target: tuple[KeyColumn, ...]
) -> OriginalKeyDiagnostics:
    left, left_keys = _original_groups(source)
    right, right_keys = _original_groups(target)
    common = left_keys.join(right_keys, on=left_keys.columns, how="semi").height
    return OriginalKeyDiagnostics(
        left, right, common, left.distinct - common, right.distinct - common
    )
