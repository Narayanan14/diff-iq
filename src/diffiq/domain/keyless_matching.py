"""Exact multiset grouping and lineage-ordered occurrence attribution."""

from dataclasses import dataclass, field
from fractions import Fraction

import polars as pl

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import rounded_number
from diffiq.domain.comparison_operands import Domain, decode_semantic, semantic_column
from diffiq.domain.comparison_rules import Rounding, validate_rules
from diffiq.domain.execution import ExecutionPlan
from diffiq.domain.matching_inputs import (
    RecordOutcome,
    add_occurrence,
    candidate_rows,
    record_ledger,
    validate_preparation,
)
from diffiq.domain.normalization_prepare import CellState
from diffiq.domain.reconciliation_preparation import PreparationResult

POSITION = "original_position"
GROUP = "group_id"
NULL_TOKEN = f"{Domain.NULL}:"


@dataclass(frozen=True, slots=True)
class KeylessEvidence:
    _groups: pl.DataFrame = field(repr=False)

    @property
    def groups(self) -> pl.DataFrame:
        """Resolved exact signatures and their side, match and surplus multiplicities."""
        return self._groups.clone()


def _round_token(token: str, rounding: Rounding) -> str:
    value = decode_semantic(token)
    if value is None or value.domain is not Domain.NUMBER or not isinstance(value.value, Fraction):
        raise ValueError("Keyless rounding requires prepared numeric operands.")
    return f"{Domain.NUMBER}:{Fraction(rounded_number(value.value, rounding))}"


def _projections(
    plan: ExecutionPlan, preparation: PreparationResult, side_index: int
) -> pl.DataFrame:
    rows = candidate_rows(preparation.populations[side_index], POSITION).select(POSITION)
    epoch = plan.source.epoch if side_index == 0 else plan.target.epoch
    columns: list[pl.Series] = []
    for index, (pair, rules) in enumerate(plan.rules):
        validate_rules(rules, numeric=True, temporal=False, date=False, keyless=True)
        binding = pair.source if side_index == 0 else pair.target
        tokens = semantic_column(preparation.prepared[side_index], binding, epoch)[rows[POSITION]]
        if tokens["state"].is_in([CellState.FAILED, CellState.EXCEL_ERROR]).any():
            raise ValueError("Failed signature operands cannot participate in keyless matching.")
        normalized = tokens["normalized"]
        if rules.rounding is not None:
            rounding = rules.rounding
            normalized = normalized.map_elements(
                lambda token: _round_token(token, rounding), return_dtype=pl.String
            )
        columns.extend(
            (
                normalized.fill_null(NULL_TOKEN).alias(f"signature_{index}"),
                tokens["original"].fill_null(NULL_TOKEN).alias(f"original_{index}"),
            )
        )
    return rows.hstack(columns)


def _shared(rows: pl.DataFrame, opposite: pl.DataFrame, keys: list[str], flag: str) -> pl.DataFrame:
    available = opposite.group_by(keys).len(name="_available")
    return (
        add_occurrence(rows, keys, POSITION)
        .join(available, on=keys, how="left", validate="m:1", maintain_order="left")
        .with_columns((pl.col("_occurrence") <= pl.col("_available").fill_null(0)).alias(flag))
        .drop("_available", "_occurrence")
    )


def _attribute(
    rows: pl.DataFrame, remaining_opposite: pl.DataFrame, surplus: RecordOutcome
) -> pl.DataFrame:
    exact = rows.filter(pl.col("_exact")).with_columns(
        pl.lit(RecordOutcome.EXACT.value).alias("outcome")
    )
    residual = _shared(rows.filter(~pl.col("_exact")), remaining_opposite, [GROUP], "_rules")
    residual = residual.with_columns(
        pl.when(pl.col("_rules"))
        .then(pl.lit(RecordOutcome.RULES.value))
        .otherwise(pl.lit(surplus.value))
        .alias("outcome")
    )
    return pl.concat(
        [exact.select(POSITION, GROUP, "outcome"), residual.select(POSITION, GROUP, "outcome")]
    )


def reconcile_keyless(
    plan: ExecutionPlan, preparation: PreparationResult
) -> tuple[KeylessEvidence, tuple[pl.DataFrame, pl.DataFrame]]:
    if (
        plan.assessment.basis.settings.mode is not ComparisonMode.KEYLESS
        or preparation.failure
        or preparation.attempt_id != plan.attempt_id
    ):
        raise ValueError("Keyless matching requires this attempt's successful preparation.")
    validate_preparation(plan, preparation.prepared, preparation.populations)
    source, target = preparation.populations
    left, right = (_projections(plan, preparation, index) for index in range(2))
    signatures = [f"signature_{i}" for i in range(len(plan.rules))]
    groups = (
        pl.concat([left.select(signatures), right.select(signatures)])
        .unique(maintain_order=True)
        .with_row_index(GROUP)
    )
    left, right = (
        rows.join(groups, on=signatures, how="left", validate="m:1", maintain_order="left").drop(
            signatures
        )
        for rows in (left, right)
    )
    originals = [GROUP, *[f"original_{i}" for i in range(len(plan.rules))]]
    left_exact = _shared(left, right, originals, "_exact").select(POSITION, GROUP, "_exact")
    right_exact = _shared(right, left, originals, "_exact").select(POSITION, GROUP, "_exact")
    left_attributed = _attribute(
        left_exact, right_exact.filter(~pl.col("_exact")), RecordOutcome.SOURCE_ONLY
    )
    right_attributed = _attribute(
        right_exact, left_exact.filter(~pl.col("_exact")), RecordOutcome.TARGET_ONLY
    )
    for name, rows in (("source", left_attributed), ("target", right_attributed)):
        totals = rows.group_by(GROUP).agg(
            pl.len().alias(f"{name}_occurrences"),
            (pl.col("outcome") == RecordOutcome.EXACT).sum().alias(f"_{name}_exact"),
            (pl.col("outcome") == RecordOutcome.RULES).sum().alias(f"_{name}_rules"),
        )
        groups = groups.join(totals, on=GROUP, how="left", validate="1:1", maintain_order="left")
    groups = groups.with_columns(pl.exclude(GROUP, *signatures).fill_null(0))
    matches = pl.col("_source_exact") + pl.col("_source_rules")
    if not groups.select(
        (
            (pl.col("_source_exact") == pl.col("_target_exact"))
            & (pl.col("_source_rules") == pl.col("_target_rules"))
            & (matches == pl.min_horizontal("source_occurrences", "target_occurrences"))
        ).all()
    ).item():
        raise ValueError("Keyless attribution did not conserve the signature populations.")
    groups = (
        groups.with_columns(
            (pl.col("source_occurrences") - matches).alias("source_only"),
            (pl.col("target_occurrences") - matches).alias("target_only"),
        )
        .rename({"_source_exact": "exact_matches", "_source_rules": "rule_matches"})
        .drop("_target_exact", "_target_rules")
    )
    return KeylessEvidence(groups), (
        record_ledger(source, left_attributed, GROUP),
        record_ledger(target, right_attributed, GROUP),
    )
