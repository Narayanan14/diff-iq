"""Keyed and positional reconciliation with compact R10 outcomes."""

from dataclasses import dataclass, field
from decimal import Decimal

import polars as pl

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome, RuleResult, evaluate, explain
from diffiq.domain.comparison_operands import (
    Domain,
    operand_at,
    semantic_column,
    semantic_operand,
)
from diffiq.domain.execution import ExecutionPlan
from diffiq.domain.matching_inputs import (
    RecordOutcome,
    candidate_rows,
    record_ledger,
    shared_occurrences,
    validate_preparation,
)
from diffiq.domain.normalization_prepare import CellState
from diffiq.domain.reconciliation_preparation import PreparationResult

SOURCE = "source_position"
TARGET = "target_position"
CELL_OUTCOMES = tuple(Outcome)
_CELL_CODES = {outcome: code for code, outcome in enumerate(CELL_OUTCOMES)}
_PRECEDENCE = {
    Outcome.EXACT: 0,
    Outcome.NULL: 0,
    Outcome.NORMALIZED: 1,
    Outcome.ROUNDED: 1,
    Outcome.TOLERANCE: 1,
    Outcome.VALUE_MISMATCH: 2,
    Outcome.NULL_MISMATCH: 2,
    Outcome.ERROR: 3,
}
_PAIR_OUTCOMES = (
    RecordOutcome.EXACT,
    RecordOutcome.RULES,
    RecordOutcome.MISMATCH,
    RecordOutcome.ERROR,
)


@dataclass(frozen=True, slots=True)
class AppliedRuleFacts:
    rounded: tuple[Decimal, Decimal] | None = None
    checks: tuple[tuple[str, bool], ...] = ()


@dataclass(frozen=True, slots=True)
class PairedEvidence:
    _pairs: pl.DataFrame = field(repr=False)
    _cells: pl.DataFrame = field(repr=False)
    _rule_facts: tuple[pl.DataFrame | None, ...] = field(default=(), repr=False)

    @property
    def rule_evidence_bytes(self) -> int:
        return sum(int(frame.estimated_size()) for frame in self._rule_facts if frame is not None)

    def rule_facts(self, pair_id: int, column_index: int) -> AppliedRuleFacts:
        if len(self._rule_facts) != self._cells.width - 1:
            raise ValueError("Execution-time comparison details are unavailable.")
        facts = self._rule_facts[column_index]
        if facts is None:
            return AppliedRuleFacts()
        source, target, checks = facts.row(pair_id)
        return AppliedRuleFacts(
            (Decimal(source), Decimal(target)) if source is not None else None,
            tuple(
                (label, digit == "1")
                for label, digit in zip(
                    ("Absolute tolerance", "Relative tolerance", "Temporal tolerance"),
                    checks,
                    strict=True,
                )
                if digit != "-"
            ),
        )

    @property
    def pairs(self) -> pl.DataFrame:
        return self._pairs.clone()

    @property
    def cell_codes(self) -> pl.DataFrame:
        """Pair ID and one UInt8 column per active ordinary mapping, in plan order."""
        return self._cells.clone()

    def explain_cell(
        self, plan: ExecutionPlan, preparation: PreparationResult, pair_id: int, column_index: int
    ) -> RuleResult:
        if not 0 <= pair_id < self._pairs.height or not 0 <= column_index < len(plan.rules):
            raise ValueError("Select a pair and ordinary mapped column from this result.")
        source, target = self._pairs.select(SOURCE, TARGET).row(pair_id)
        pair, rules = plan.rules[column_index]
        return explain(
            operand_at(preparation.prepared[0], pair.source, source, epoch=plan.source.epoch),
            operand_at(preparation.prepared[1], pair.target, target, epoch=plan.target.epoch),
            rules,
            CELL_OUTCOMES[self._cells[f"column_{column_index}"][pair_id]],
        )


def _identical_inputs(
    plan: ExecutionPlan, preparation: PreparationResult, candidates: pl.DataFrame, *, source: bool
) -> pl.DataFrame:
    name = SOURCE if source else TARGET
    index = 0 if source else 1
    epoch = plan.source.epoch if source else plan.target.epoch
    positions = candidates[name]
    columns = []
    for column_index, (pair, rules) in enumerate(plan.rules):
        binding = pair.source if source else pair.target
        tokens = semantic_column(preparation.prepared[index], binding, epoch)[positions]
        expr = pl.col("normalized")
        if rules.nulls_equal:
            expr = (
                pl.when(pl.col("state").is_in([CellState.ORIGINAL_NULL, CellState.NORMALIZED_NULL]))
                .then(pl.lit(f"{Domain.NULL}:"))
                .otherwise(expr)
            )
        columns.append(tokens.select(expr.alias(f"value_{column_index}")).to_series())
    return candidates.hstack(columns).drop_nulls()


def _multiple_keys(table: pl.DataFrame, keys: list[str]) -> pl.DataFrame:
    return table.group_by(keys).len().filter(pl.col("len") > 1).select(keys)


def _residuals(
    left: pl.DataFrame, right: pl.DataFrame, keys: list[str]
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    left_unresolved = left.join(
        pl.concat([_multiple_keys(left, keys), _multiple_keys(right, keys)]).unique(),
        on=keys,
        how="semi",
    ).join(right.select(keys).unique(), on=keys, how="semi")
    right_unresolved = right.join(left_unresolved.select(keys).unique(), on=keys, how="semi")
    # Only singleton residuals can become pairs. Other one-sided rows remain surplus.
    pairs = (
        left.filter(~pl.struct(keys).is_duplicated())
        .join(
            right.filter(~pl.struct(keys).is_duplicated()),
            on=keys,
            how="inner",
            validate="1:1",
        )
        .select(SOURCE, TARGET)
    )
    return pairs, left_unresolved.select(SOURCE), right_unresolved.select(TARGET)


def _key_pairs(
    plan: ExecutionPlan,
    preparation: PreparationResult,
    candidates: tuple[pl.DataFrame, pl.DataFrame],
) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    left_keys, right_keys = (population.keys for population in preparation.populations)
    assert left_keys is not None and right_keys is not None
    keys = left_keys.columns[1:]
    left = left_keys.join(candidates[0], on="record_id", validate="1:1").drop("record_id")
    right = right_keys.join(candidates[1], on="record_id", validate="1:1").drop("record_id")
    duplicated = pl.concat([_multiple_keys(left, keys), _multiple_keys(right, keys)]).unique()
    if duplicated.is_empty():
        return (
            left.join(right, on=keys, how="inner", validate="1:1")
            .select(SOURCE, TARGET)
            .with_columns(pl.lit("KEY").alias("basis")),
            left.select(SOURCE).head(0),
            right.select(TARGET).head(0),
        )
    duplicate_left = left.join(duplicated, on=keys, how="semi")
    duplicate_right = right.join(duplicated, on=keys, how="semi")
    left_identity = _identical_inputs(plan, preparation, duplicate_left, source=True)
    right_identity = _identical_inputs(plan, preparation, duplicate_right, source=False)
    exact = shared_occurrences(
        left_identity,
        right_identity,
        [*keys, *[f"value_{i}" for i in range(len(plan.rules))]],
        SOURCE,
        TARGET,
    )
    residual, unresolved_left, unresolved_right = _residuals(
        duplicate_left.join(exact.select(SOURCE), on=SOURCE, how="anti"),
        duplicate_right.join(exact.select(TARGET), on=TARGET, how="anti"),
        keys,
    )
    unique = (
        left.join(duplicated, on=keys, how="anti")
        .join(right.join(duplicated, on=keys, how="anti"), on=keys, how="inner", validate="1:1")
        .select(SOURCE, TARGET)
    )
    return (
        pl.concat(
            [
                unique.with_columns(pl.lit("KEY").alias("basis")),
                exact.with_columns(pl.lit("IDENTICAL_FIRST").alias("basis")),
                residual.with_columns(pl.lit("UNAMBIGUOUS_RESIDUAL").alias("basis")),
            ]
        ),
        unresolved_left,
        unresolved_right,
    )


def _classify(
    plan: ExecutionPlan, preparation: PreparationResult, pairs: pl.DataFrame
) -> PairedEvidence:
    pairs = pairs.sort(SOURCE).with_row_index("pair_id")
    precedence = bytearray(pairs.height)
    cell_codes = [pairs["pair_id"]]
    retained_facts: list[pl.DataFrame | None] = []
    source_positions, target_positions = pairs[SOURCE], pairs[TARGET]
    source_ids = preparation.prepared[0].record_ids.gather(source_positions)
    target_ids = preparation.prepared[1].record_ids.gather(target_positions)
    for index, (pair, rules) in enumerate(plan.rules):
        if pairs.is_empty():
            cell_codes.append(pl.Series(f"column_{index}", [], dtype=pl.UInt8))
            retained_facts.append(None)
            continue
        left = semantic_column(preparation.prepared[0], pair.source, plan.source.epoch)[
            source_positions
        ]
        right = semantic_column(preparation.prepared[1], pair.target, plan.target.epoch)[
            target_positions
        ]
        codes = bytearray(pairs.height)
        facts: list[tuple[str | None, str | None, str]] | None = (
            []
            if rules.rounding
            or rules.absolute is not None
            or rules.relative is not None
            or rules.temporal
            else None
        )
        for row, (source_id, target_id, source, target) in enumerate(
            zip(source_ids, target_ids, left.iter_rows(), right.iter_rows(), strict=True)
        ):
            cell = evaluate(
                semantic_operand(pair.source, source_id, *source),
                semantic_operand(pair.target, target_id, *target),
                rules,
            )
            codes[row] = _CELL_CODES[cell.outcome]
            if facts is not None:
                left_rounded, right_rounded = (
                    (str(cell.rounded[0]), str(cell.rounded[1]))
                    if cell.rounded is not None
                    else (None, None)
                )
                checks = dict(cell.checks)
                facts.append(
                    (
                        left_rounded,
                        right_rounded,
                        "".join(
                            "-" if label not in checks else ("1" if checks[label] else "0")
                            for label in (
                                "Absolute tolerance",
                                "Relative tolerance",
                                "Temporal tolerance",
                            )
                        ),
                    )
                )
            precedence[row] = max(
                precedence[row], _PRECEDENCE[cell.outcome], int(cell.normalized_null)
            )
        cell_codes.append(pl.Series(f"column_{index}", list(codes), dtype=pl.UInt8))
        retained_facts.append(
            None
            if facts is None
            else pl.DataFrame(
                facts,
                schema={"source": pl.String, "target": pl.String, "checks": pl.String},
                orient="row",
            )
        )
    outcome = pl.Series(
        "outcome", [_PAIR_OUTCOMES[rank].value for rank in precedence], dtype=pl.String
    )
    return PairedEvidence(
        pairs.with_columns(
            source_ids.alias("source_record_id"), target_ids.alias("target_record_id"), outcome
        ),
        pl.DataFrame(cell_codes),
        tuple(retained_facts),
    )


def reconcile_paired(
    plan: ExecutionPlan, preparation: PreparationResult
) -> tuple[PairedEvidence, tuple[pl.DataFrame, pl.DataFrame]]:
    """Classify prepared originals and established pairs in a deterministic order."""
    if preparation.failure or preparation.attempt_id != plan.attempt_id:
        raise ValueError("Paired matching requires this attempt's successful preparation.")
    validate_preparation(plan, preparation.prepared, preparation.populations)
    source, target = preparation.populations
    left, right = candidate_rows(source, SOURCE), candidate_rows(target, TARGET)
    mode = plan.assessment.basis.settings.mode
    if mode is ComparisonMode.KEY_BASED:
        pairs, left_unresolved, right_unresolved = _key_pairs(plan, preparation, (left, right))
    elif mode is ComparisonMode.ROW_POSITION:
        count = min(left.height, right.height)
        pairs = (
            left.select(SOURCE)
            .head(count)
            .hstack(right.select(TARGET).head(count))
            .with_columns(pl.lit("POSITION").alias("basis"))
        )
        left_unresolved, right_unresolved = (
            left.select(SOURCE).head(0),
            right.select(TARGET).head(0),
        )
    else:
        raise ValueError("Paired matching requires keyed or positional mode.")
    evidence = _classify(plan, preparation, pairs)
    ledgers = []
    for population, candidates, name, unresolved, surplus in (
        (source, left, SOURCE, left_unresolved, RecordOutcome.SOURCE_ONLY),
        (target, right, TARGET, right_unresolved, RecordOutcome.TARGET_ONLY),
    ):
        attributed = (
            candidates.join(
                evidence.pairs.select(name, "pair_id", "outcome"),
                on=name,
                how="left",
                validate="1:1",
            )
            .join(
                unresolved.with_columns(pl.lit(True).alias("_unresolved")),
                on=name,
                how="left",
                validate="1:1",
            )
            .with_columns(
                pl.coalesce(
                    "outcome",
                    pl.when(pl.col("_unresolved"))
                    .then(pl.lit(RecordOutcome.DUPLICATE_UNRESOLVED.value))
                    .otherwise(pl.lit(surplus.value)),
                ).alias("outcome")
            )
            .select(pl.col(name).alias("original_position"), "pair_id", "outcome")
        )
        ledgers.append(record_ledger(population, attributed, "pair_id"))
    return evidence, (ledgers[0], ledgers[1])
