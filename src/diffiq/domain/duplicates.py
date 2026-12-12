"""Original duplicate evidence and version-bound preparation settings (R08)."""

from dataclasses import dataclass
from enum import StrEnum

import polars as pl

from diffiq.domain.dataset import Dataset
from diffiq.domain.keys import project_key_column
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.profiling import ProfileLimitError
from diffiq.domain.sources import Side


class DuplicateBasis(StrEnum):
    EXACT = "Exact records"
    KEY = "Deduplication key"


class Retention(StrEnum):
    FIRST = "Keep First"
    LAST = "Keep Last"
    ORDERED = "By ordering columns"


class TiePolicy(StrEnum):
    UNRESOLVED = "Leave unresolved"
    FIRST = "Keep First"
    LAST = "Keep Last"
    STRICT = "Strict"


class PreparationErrorPolicy(StrEnum):
    STRICT = "Strict"
    CONTINUE = "Report and continue"


class ResidualDuplicatePolicy(StrEnum):
    EXCLUDE = "Exclude and report"
    STRICT = "Strict"
    IDENTICAL_FIRST = "Match identical records first"


@dataclass(frozen=True, slots=True)
class OrderColumn:
    column: ColumnBinding
    descending: bool = False
    nulls_last: bool = True


@dataclass(frozen=True, slots=True)
class DeduplicationConfig:
    enabled: bool = False
    basis: DuplicateBasis = DuplicateBasis.EXACT
    key: tuple[ColumnBinding, ...] = ()
    retention: Retention = Retention.FIRST
    order: tuple[OrderColumn, ...] = ()
    tie: TiePolicy = TiePolicy.UNRESOLVED

    @property
    def effective(self) -> "DeduplicationConfig":
        if not self.enabled:
            return DeduplicationConfig()
        ordered = self.retention is Retention.ORDERED
        return DeduplicationConfig(
            True,
            self.basis,
            self.key if self.basis is DuplicateBasis.KEY else (),
            self.retention,
            self.order if ordered else (),
            self.tie if ordered else TiePolicy.UNRESOLVED,
        )


@dataclass(frozen=True, slots=True)
class DuplicateSettings:
    source: DeduplicationConfig = DeduplicationConfig()
    target: DeduplicationConfig = DeduplicationConfig()
    errors: PreparationErrorPolicy = PreparationErrorPolicy.STRICT
    residual: ResidualDuplicatePolicy = ResidualDuplicatePolicy.EXCLUDE

    def for_side(self, side: Side) -> DeduplicationConfig:
        return self.source if side is Side.SOURCE else self.target


def column_choices[Options](dataset: Dataset[Options]) -> tuple[ColumnBinding, ...]:
    return tuple(
        ColumnBinding(dataset.identity.version, column.internal_id, column.label, column.position)
        for column in dataset.columns
    )


def validate_config(config: DeduplicationConfig, choices: tuple[ColumnBinding, ...]) -> None:
    sort_columns = tuple(item.column for item in config.order)
    if len(set(config.key)) != len(config.key) or len(set(sort_columns)) != len(sort_columns):
        raise ValueError("Use each column at most once within the key or ordering list.")
    active = config.effective
    if active.enabled and active.basis is DuplicateBasis.KEY and not active.key:
        raise ValueError("Select at least one deduplication key column.")
    if active.retention is Retention.ORDERED and not active.order:
        raise ValueError("Select at least one ordering column.")
    if not set((*active.key, *(item.column for item in active.order))) <= set(choices):
        raise ValueError("Rebind active deduplication columns to the current dataset.")


@dataclass(frozen=True, slots=True)
class OriginalDuplicates:
    total: int
    excel_error_records: int
    duplicate_groups: int
    duplicate_records: int
    excess: int


def duplicate_work_bytes(values: pl.DataFrame) -> int:
    """Reserve typed equality projections, grouping scratch and the row audit."""
    rows, width = values.shape
    return 6 * int(values.estimated_size()) + rows * (72 * width + 256)


def admit_duplicate_work(values: pl.DataFrame, *, work_bytes: int, component_cells: int) -> None:
    if values.height * values.width > component_cells or duplicate_work_bytes(values) > work_bytes:
        raise ProfileLimitError


def original_duplicate_counts(values: pl.DataFrame, epoch: str) -> OriginalDuplicates:
    if not values.height:
        return OriginalDuplicates(0, 0, 0, 0, 0)
    columns = [project_key_column(series, epoch, shared_calendar=False) for series in values]
    errors = (
        pl.DataFrame([column.errors.rename(column.values.name) for column in columns])
        .select(pl.any_horizontal(pl.all()))
        .to_series()
    )
    groups = (
        pl.DataFrame([column.values for column in columns])
        .filter(~errors)
        .group_by(values.columns)
        .len(name="occurrences")
        .filter(pl.col("occurrences") > 1)
    )
    affected = int(groups["occurrences"].sum())
    return OriginalDuplicates(
        values.height, int(errors.sum()), groups.height, affected, affected - groups.height
    )
