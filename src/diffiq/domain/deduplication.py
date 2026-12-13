"""Columnar R08 preparation over original or explicitly supplied working operands."""

from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from uuid import UUID

import polars as pl

from diffiq.domain.dataset import Dataset, ValueKind
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    PreparationErrorPolicy,
    Retention,
    TiePolicy,
    column_choices,
    validate_config,
)
from diffiq.domain.keys import project_key_column

EXCEL_ERROR = "EXCEL_CELL_ERROR"
CONVERSION_FAILED = "CONVERSION_ERROR"
MISSING_KEY = "MISSING_DEDUPLICATION_KEY"


class PreparationPending(ValueError):
    """A native preview requires explicit typed preparation before it can run."""


@dataclass(frozen=True, slots=True)
class Operand:
    value: pl.Series
    failure: pl.Series
    domain: pl.Series | None = None


@dataclass(frozen=True, slots=True)
class WorkingOperands:
    """R09 handoff. Equality keys are exact and order ranks preserve typed order.

    Failure codes and valid null values occupy separate columns. IDs align with the
    immutable original dataset. Exact-record grouping always uses originals.
    """

    version: UUID
    record_ids: pl.Series
    keys: dict[str, Operand]
    ordering: dict[str, Operand]


@dataclass(frozen=True, slots=True)
class DeduplicationAudit[Options]:
    dataset: Dataset[Options]
    config: DeduplicationConfig
    blocked: bool
    removed: int
    unresolved_groups: int
    _rows: pl.DataFrame = field(repr=False)

    @property
    def row_count(self) -> int:
        return self._rows.height

    @property
    def retained(self) -> int:
        return self.row_count - self.removed

    def retained_ids(self) -> pl.Series:
        if self.blocked:
            raise ValueError("Blocked preparation has no working population.")
        return self._rows.filter(~pl.col("removed"))["record_id"]

    def estimated_size(self) -> int:
        return int(self._rows.estimated_size())

    def preparation_membership(self) -> pl.DataFrame:
        return self._rows.select(pl.col("_row").alias("original_position"), "record_id", "removed")

    def investigation_rows(self) -> pl.DataFrame:
        return self._rows.select("record_id", "group", "reason")

    def has_input_issues(self) -> bool:
        return bool(
            self._rows.select(
                pl.any_horizontal("excel_error", "conversion_failed", "missing_key").any()
            ).item()
        )

    def group_sizes(self) -> pl.Series:
        return self._rows.filter(pl.col("group").is_not_null()).group_by("group").len()["len"]

    def input_issue_count(self) -> int:
        return int(
            self._rows.select(
                pl.any_horizontal("excel_error", "conversion_failed", "missing_key").sum()
            ).item()
        )

    def page(self, offset: int, length: int) -> pl.DataFrame:
        if offset < 0 or not 1 <= length <= 100:
            raise ValueError("Select a nonnegative offset and up to 100 audit records.")
        return self._rows.slice(offset, length).drop("_row")

    def operand_page(self, offset: int, length: int) -> pl.DataFrame | None:
        """Return original key/order values if their display page fits the payload budget."""
        if offset < 0 or not 1 <= length <= 100:
            raise ValueError("Select a nonnegative offset and up to 100 audit records.")
        names = tuple(
            dict.fromkeys(
                [item.internal_id for item in self.config.key]
                + [item.column.internal_id for item in self.config.order]
            )
        )
        if not names:
            return pl.DataFrame()
        positions = self._rows["_row"].slice(offset, length)
        if len(positions) * len(names) > 2_000:
            return None
        values = self.dataset.values.select(names)[positions]
        return values if 6 * values.estimated_size() <= 256 * 1024 else None


def original_operand(values: pl.Series, epoch: str) -> Operand:
    projected = project_key_column(values, epoch, shared_calendar=False)
    failure = (
        projected.errors.to_frame("invalid")
        .select(pl.when("invalid").then(pl.lit(EXCEL_ERROR)).otherwise(None).alias("failure"))
        .to_series()
    )
    return Operand(projected.values, failure)


def _order_value(encoded: str) -> tuple[str, str | Decimal | Fraction]:
    family, _, value = encoded.partition(":")
    if family == "number":
        return family, Decimal(value)
    if family in {"date", "datetime", "time", "duration"}:
        calendar, _, serial = value.partition(":")
        return f"{family}:{calendar}", Fraction(serial)
    return family, value


def original_order(values: pl.Series, epoch: str) -> Operand:
    original = original_operand(values, epoch)
    if values.dtype == pl.String:
        domain = (
            values.to_frame("value")
            .select(pl.when(pl.col("value").is_not_null()).then(pl.lit("text")).otherwise(None))
            .to_series()
        )
        return Operand(original.value.rank("dense").cast(pl.UInt64), original.failure, domain)
    return rank_order_operand(original)


def rank_order_operand(
    original: Operand,
    *,
    order_key: Callable[[str], tuple[str, str | Decimal | Fraction]] = _order_value,
) -> Operand:
    pairs = [(value, order_key(value)) for value in original.value.drop_nulls().unique()]
    pairs.sort(key=lambda item: item[1])
    labels = pl.Series("label", [value for value, _ in pairs], dtype=pl.String)
    domains = pl.Series("domain", [key[0] for _, key in pairs], dtype=pl.String)
    ranks = pl.int_range(0, len(pairs), dtype=pl.UInt64, eager=True)
    return Operand(
        original.value.replace_strict(labels, ranks, default=None, return_dtype=pl.UInt64),
        original.failure,
        original.value.replace_strict(labels, domains, default=None, return_dtype=pl.String),
    )


def _failure(operands: list[Operand], code: str, rows: int) -> pl.Series:
    if not operands:
        return pl.repeat(False, rows, dtype=pl.Boolean, eager=True)
    return (
        pl.DataFrame(
            {str(index): operand.failure == code for index, operand in enumerate(operands)}
        )
        .select(pl.any_horizontal(pl.all()).fill_null(False))
        .to_series()
    )


def _groups(rows: pl.DataFrame, keys: list[Operand], *, require_present: bool) -> pl.DataFrame:
    names = [f"_key_{index}" for index in range(len(keys))]
    key_errors = _failure(keys, EXCEL_ERROR, rows.height) | _failure(
        keys, CONVERSION_FAILED, rows.height
    )
    values = pl.DataFrame(
        [operand.value.rename(name) for operand, name in zip(keys, names, strict=True)]
    )
    missing = (
        pl.DataFrame(
            {
                name: values[name].is_null() & operand.failure.is_null()
                for operand, name in zip(keys, names, strict=True)
            }
        )
        .select(pl.any_horizontal(pl.all()))
        .to_series()
        if require_present
        else pl.repeat(False, rows.height, dtype=pl.Boolean, eager=True)
    )
    grouped = (
        rows.select("_row", "ingested_row")
        .hstack(values)
        .filter(~(key_errors | missing))
        .select(
            "_row",
            pl.col("ingested_row").min().over(names).alias("group"),
            pl.len().over(names).alias("_size"),
        )
    )
    return rows.with_columns(missing.alias("missing_key")).join(
        grouped, on="_row", how="left", maintain_order="left"
    )


def _order_candidates(
    rows: pl.DataFrame, order: list[Operand], config: DeduplicationConfig
) -> tuple[pl.DataFrame, pl.DataFrame, bool]:
    if not order:
        return (
            rows.filter(pl.col("_size") > 1),
            rows.with_columns(pl.lit(False).alias("_order_error")),
            False,
        )

    names = [f"_order_{index}" for index in range(len(order))]
    domains = [f"_domain_{index}" for index in range(len(order))]
    order_errors = _failure(order, EXCEL_ERROR, rows.height) | _failure(
        order, CONVERSION_FAILED, rows.height
    )
    operands = rows.hstack(
        [item.value.rename(name) for name, item in zip(names, order, strict=True)]
        + [
            item.domain.rename(name)
            for name, item in zip(domains, order, strict=True)
            if item.domain is not None
        ]
    ).with_columns(order_errors.alias("_bad_order"))
    known = operands.filter(pl.col("group").is_not_null()).with_columns(
        ((pl.col("_size") > 1) & pl.col("_bad_order").any().over("group")).alias("_order_error")
    )
    # Mixed native domains require explicit typing. Do not impose a cross-kind ordering.
    candidates = known.filter((pl.col("_size") > 1) & ~pl.col("_order_error"))
    incompatible = (
        candidates.group_by("group")
        .agg(*(pl.col(name).drop_nulls().n_unique().alias(name) for name in domains))
        .filter(pl.any_horizontal(pl.col(name) > 1 for name in domains))
        .select("group")
    )

    ranked = candidates.join(incompatible, on="group", how="anti").sort(
        ["group", *names, "ingested_row"],
        descending=[False, *(item.descending for item in config.order), False],
        nulls_last=[False, *(item.nulls_last for item in config.order), False],
    )
    best = ranked.filter(
        pl.all_horizontal(
            pl.col(name).eq_missing(pl.col(name).first().over("group")) for name in names
        )
    )
    annotated = rows.join(
        known.select("_row", "_order_error"), on="_row", how="left", maintain_order="left"
    ).with_columns(pl.col("_order_error").fill_null(False))
    return best, annotated, not incompatible.is_empty()


def _decisions(candidates: pl.DataFrame, config: DeduplicationConfig) -> pl.DataFrame:
    pick_last = config.retention is Retention.LAST or (
        config.retention is Retention.ORDERED and config.tie is TiePolicy.LAST
    )
    best = pl.col("record_id").sort_by("ingested_row")
    winner = best.last() if pick_last else best.first()
    unresolved = config.retention is Retention.ORDERED and config.tie in (
        TiePolicy.UNRESOLVED,
        TiePolicy.STRICT,
    )
    return candidates.group_by("group").agg(
        winner.alias("retained_record_id"),
        (pl.len() > 1 if unresolved else pl.lit(False)).alias("_tie"),
    )


def _check_operand(original: pl.Series, operand: Operand, *, is_order: bool) -> None:
    expected_type = pl.UInt64 if is_order else pl.String
    if (
        operand.value.dtype != expected_type
        or len(operand.value) != len(original)
        or operand.failure.dtype != pl.String
        or len(operand.failure) != len(original)
        or (
            is_order
            and (
                operand.domain is None
                or operand.domain.dtype != pl.String
                or len(operand.domain) != len(original)
            )
        )
    ):
        raise ValueError("Supplied preparation operands do not match the original population.")
    unknown = operand.failure.is_not_null() & ~operand.failure.is_in(
        [EXCEL_ERROR, CONVERSION_FAILED]
    )
    if unknown.any():
        raise ValueError("Supplied preparation operands contain an unknown failure code.")
    if original.dtype != pl.String:
        original_errors = (original.struct.field("kind") == ValueKind.EXCEL_ERROR).fill_null(False)
        if (original_errors & (operand.failure != EXCEL_ERROR).fill_null(True)).any():
            raise ValueError("Supplied preparation operands omit original Excel error evidence.")
    if is_order and operand.domain is not None:
        if (
            operand.failure.is_null() & (operand.value.is_null() != operand.domain.is_null())
        ).any():
            raise ValueError("Supplied ordered values require consistent domain evidence.")


def prepare_deduplication[Options](
    dataset: Dataset[Options],
    config: DeduplicationConfig,
    policy: PreparationErrorPolicy,
    *,
    epoch: str,
    working: WorkingOperands | None = None,
) -> DeduplicationAudit[Options]:
    """Select retained originals and build one prospective audit row per original."""
    validate_config(config, column_choices(dataset))
    active = config.effective
    rows = dataset.lineage.with_row_index("_row")
    if not active.enabled or rows.is_empty():
        reason = "DEDUPLICATION_DISABLED" if not active.enabled else "UNIQUE"
        return DeduplicationAudit(
            dataset,
            active,
            False,
            0,
            0,
            rows.with_columns(
                pl.lit(None, dtype=pl.UInt64).alias("group"),
                pl.lit(None, dtype=pl.UInt64).alias("retained_record_id"),
                *(
                    pl.lit(False).alias(name)
                    for name in ("excel_error", "conversion_failed", "missing_key", "removed")
                ),
                pl.lit(reason).alias("reason"),
            ).sort("ingested_row"),
        )

    values = dataset.values
    if working is not None and (
        working.version != dataset.identity.version
        or not working.record_ids.equals(rows["record_id"])
    ):
        raise ValueError("Supplied preparation operands refer to a different original population.")
    require_present = active.basis is DuplicateBasis.KEY
    key_names = [item.internal_id for item in active.key] if require_present else values.columns
    keys = []
    for name in key_names:
        if working is None or not require_present:
            keys.append(original_operand(values[name], epoch))
        else:
            operand = working.keys[name]
            _check_operand(values[name], operand, is_order=False)
            keys.append(operand)
    order = []
    for item in active.order:
        name = item.column.internal_id
        if working is None:
            order.append(original_order(values[name], epoch))
        else:
            operand = working.ordering[name]
            _check_operand(values[name], operand, is_order=True)
            order.append(operand)
    rows = _groups(rows, keys, require_present=require_present)
    candidates, rows, pending_order = _order_candidates(rows, order, active)
    rows = rows.join(_decisions(candidates, active), on="group", how="left", maintain_order="left")
    rows = rows.with_columns(
        _failure(keys + order, EXCEL_ERROR, rows.height).alias("excel_error"),
        _failure(keys + order, CONVERSION_FAILED, rows.height).alias("conversion_failed"),
        pl.col("_tie").fill_null(False),
    )
    failures = pl.col("excel_error") | pl.col("conversion_failed") | pl.col("missing_key")
    blocked = bool(
        rows.select(
            (failures.any() & (policy is PreparationErrorPolicy.STRICT))
            | (pl.col("_tie").any() & (active.tie is TiePolicy.STRICT))
        ).item()
    )
    if pending_order and not blocked:
        raise PreparationPending(
            "An ordering group mixes incompatible native kinds. Explicit typed preparation is required."
        )
    unresolved = pl.col("_tie") | pl.col("_order_error")
    rows = (
        rows.with_columns(
            pl.when(unresolved | pl.lit(blocked))
            .then(None)
            .otherwise("retained_record_id")
            .alias("retained_record_id")
        )
        .with_columns(
            pl.col("record_id").ne(pl.col("retained_record_id")).fill_null(False).alias("removed")
        )
        .with_columns(
            pl.when(pl.col("_order_error"))
            .then(pl.lit("ORDERING_ERROR_GROUP"))
            .when(pl.col("_tie"))
            .then(pl.lit("ORDERING_TIE"))
            .when(pl.col("missing_key"))
            .then(pl.lit(MISSING_KEY))
            .when(pl.col("excel_error"))
            .then(pl.lit(EXCEL_ERROR))
            .when(pl.col("conversion_failed"))
            .then(pl.lit(CONVERSION_FAILED))
            .when(pl.lit(blocked))
            .then(pl.lit("PREPARATION_BLOCKED"))
            .when(pl.col("removed"))
            .then(pl.lit("DUPLICATE_REMOVED"))
            .when(pl.col("retained_record_id").is_not_null())
            .then(pl.lit("STRATEGY_SURVIVOR"))
            .otherwise(pl.lit("UNIQUE"))
            .alias("reason")
        )
    )
    return DeduplicationAudit(
        dataset,
        active,
        blocked,
        int(rows["removed"].sum()),
        rows.filter(unresolved)["group"].n_unique(),
        rows.drop("_size", "_tie", "_order_error").sort("ingested_row"),
    )
