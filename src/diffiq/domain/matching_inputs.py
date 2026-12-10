"""Exact columnar matching inputs and record vocabulary."""

from enum import StrEnum

import polars as pl

from diffiq.domain.execution import ExecutionPlan
from diffiq.domain.normalization_prepare import PreparedDataset
from diffiq.domain.reconciliation_preparation import PreparationDisposition, PreparedPopulation


class RecordOutcome(StrEnum):
    EXACT = "EXACT_MATCH"
    RULES = "MATCH_WITH_RULES"
    MISMATCH = "MISMATCH"
    ERROR = "CONVERSION_ERROR"
    SOURCE_ONLY = "SOURCE_ONLY"
    TARGET_ONLY = "TARGET_ONLY"
    INVALID_KEY = "INVALID_KEY"
    DEDUPLICATED = "DEDUPLICATED"
    DUPLICATE_EXCLUDED = "DUPLICATE_EXCLUDED"
    DUPLICATE_UNRESOLVED = "DUPLICATE_UNRESOLVED"


def candidate_rows(population: PreparedPopulation, name: str) -> pl.DataFrame:
    return population.records.filter(
        pl.col("disposition") == PreparationDisposition.PENDING_MATCH
    ).select(pl.col("original_position").alias(name), "record_id")


def add_occurrence(table: pl.DataFrame, keys: list[str], position: str) -> pl.DataFrame:
    return table.with_columns(pl.col(position).cum_count().over(keys).alias("_occurrence"))


def shared_occurrences(
    left: pl.DataFrame, right: pl.DataFrame, keys: list[str], source: str, target: str
) -> pl.DataFrame:
    """Join exact tuples and ordered occurrence numbers with at most one partner each."""
    join_keys = [*keys, "_occurrence"]
    return (
        add_occurrence(left.select(*keys, source).sort(source), keys, source)
        .join(
            add_occurrence(right.select(*keys, target).sort(target), keys, target),
            on=join_keys,
            how="inner",
            validate="1:1",
        )
        .select(source, target)
    )


def validate_preparation(
    plan: ExecutionPlan,
    originals: tuple[PreparedDataset[object], ...],
    populations: tuple[PreparedPopulation, ...],
) -> None:
    if (
        len(originals) != 2
        or len(populations) != 2
        or originals[0].dataset is not plan.source.original
        or originals[1].dataset is not plan.target.original
        or populations[0].audit.dataset is not plan.source.original
        or populations[1].audit.dataset is not plan.target.original
    ):
        raise ValueError("Matching requires preparation from the same pinned inputs.")


def record_ledger(
    population: PreparedPopulation, attributed: pl.DataFrame, reference: str
) -> pl.DataFrame:
    """Retain original preparation reasons and overlay exactly one candidate disposition."""
    matched = population.records.join(
        attributed, on="original_position", how="left", validate="1:1", maintain_order="left"
    )
    if (
        attributed.height != matched["outcome"].len() - matched["outcome"].null_count()
        or not matched.select(
            (
                pl.col("outcome").is_not_null()
                == (pl.col("disposition") == PreparationDisposition.PENDING_MATCH)
            ).all()
        ).item()
    ):
        raise ValueError("Candidate outcomes do not conserve the prepared population.")
    return matched.with_columns(
        pl.col("outcome")
        .is_not_null()
        .and_(pl.col("outcome") != RecordOutcome.DUPLICATE_UNRESOLVED)
        .fill_null(False)
        .alias("eligible"),
        pl.coalesce(
            "outcome",
            pl.when(
                pl.col("disposition").is_in(
                    [
                        PreparationDisposition.KEY_CONVERSION_ERROR,
                        PreparationDisposition.SIGNATURE_CONVERSION_ERROR,
                    ]
                )
            )
            .then(pl.lit(RecordOutcome.ERROR.value))
            .otherwise(pl.col("disposition")),
        )
        .cast(pl.Enum(RecordOutcome))
        .alias("outcome"),
    ).select("original_position", "record_id", "disposition", "outcome", "eligible", reference)
