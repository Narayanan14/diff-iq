"""Pinned preparation plans shared by setup diagnostics and deduplication preview."""

from dataclasses import dataclass
from typing import Literal

import polars as pl

from diffiq.domain.dataset import ValueKind
from diffiq.domain.duplicates import PreparationErrorPolicy
from diffiq.domain.mapping import ColumnBinding, ColumnPair
from diffiq.domain.normalization import EffectiveRule, Role
from diffiq.domain.normalization_operands import count_key_collisions
from diffiq.domain.normalization_prepare import (
    CellState,
    NormalizationLimits,
    PreparedColumn,
    PreparedDataset,
    prepare_columns,
)
from diffiq.domain.sources import Side
from diffiq.services.dataset_ingestion import ParsedDataset
from diffiq.services.ingestion_contracts import EffectiveExcelSettings


def excel_epoch(dataset: ParsedDataset) -> str:
    settings = dataset.effective_settings
    return settings.evidence.epoch if isinstance(settings, EffectiveExcelSettings) else "1900"


@dataclass(frozen=True, slots=True)
class PreparationScope:
    dataset: ParsedDataset
    rules: tuple[EffectiveRule, ...]


@dataclass(frozen=True, slots=True)
class StrictPair:
    pair: ColumnPair
    source_conversion: bool
    target_conversion: bool


def _type_family(kind: str | None) -> str | None:
    if kind in (ValueKind.INTEGER, ValueKind.DECIMAL):
        return "number"
    return kind


def required_pair(
    pair: ColumnPair,
    left: EffectiveRule | None,
    right: EffectiveRule | None,
    left_kind: ValueKind | None,
    right_kind: ValueKind | None,
) -> StrictPair | None:
    source = left.conversion if left else None
    target = right.conversion if right else None
    if source is None and target is None:
        return None
    left_type = _type_family(source.target.lower() if source else left_kind)
    right_type = _type_family(target.target.lower() if target else right_kind)
    if left_type is not None and right_type is not None and left_type != right_type:
        raise ValueError(
            f"Strict schema requires compatible configured types for {pair.source.label} and {pair.target.label}."
        )
    return StrictPair(pair, source is not None, target is not None)


@dataclass(frozen=True, slots=True)
class PreparationPlan:
    purpose: Literal["deduplication", "values"]
    primary: PreparationScope
    additional: PreparationScope | None = None
    strict_pairs: tuple[StrictPair, ...] = ()


@dataclass(frozen=True, slots=True)
class PreparationEvidence:
    columns: tuple[PreparedDataset[object], ...]
    strict_check: Literal["Pending", "Passed", "Blocked", "Not applicable"]
    failed_cells: int
    reconciliation_collisions: int = 0

    def for_side(self, side: Side) -> PreparedDataset[object] | None:
        return next((item for item in self.columns if item.dataset.identity.side is side), None)


def _prepared_column(
    evidence: PreparationEvidence, side: Side, column: ColumnBinding
) -> PreparedColumn | None:
    dataset = evidence.for_side(side)
    return dataset.column(column.internal_id) if dataset is not None else None


def _strict_passed(evidence: PreparationEvidence, checks: tuple[StrictPair, ...]) -> bool:
    for check in checks:
        left = _prepared_column(evidence, Side.SOURCE, check.pair.source)
        right = _prepared_column(evidence, Side.TARGET, check.pair.target)
        if (check.source_conversion and (left is None or left.failure_count)) or (
            check.target_conversion and (right is None or right.failure_count)
        ):
            return False
        if left is not None and right is not None and len(_domains(left) | _domains(right)) > 1:
            return False
    return True


def _domains(column: PreparedColumn) -> set[str]:
    return set(
        column.cells.select(
            pl.when(
                (pl.col("kind") == "datetime")
                & pl.col("value").str.contains(r"(?:Z|[+-][0-9]{2}:[0-9]{2})$")
            )
            .then(pl.lit("instant"))
            .when(pl.col("kind").is_in(["integer", "decimal"]))
            .then(pl.lit("number"))
            .otherwise("kind")
        )
        .to_series()
        .drop_nulls()
        .unique()
    )


def execute_plan(plan: PreparationPlan, limits: NormalizationLimits) -> PreparationEvidence:
    scopes = (plan.primary,) if plan.additional is None else (plan.primary, plan.additional)
    # Share the admitted work budget across both sides when a Strict check uses both.
    admitted = NormalizationLimits(
        work_bytes=max(1, limits.work_bytes // len(scopes)),
        component_cells=max(1, limits.component_cells // len(scopes)),
    )
    required = {
        Side.SOURCE: frozenset(check.pair.source.internal_id for check in plan.strict_pairs),
        Side.TARGET: frozenset(check.pair.target.internal_id for check in plan.strict_pairs),
    }
    columns: tuple[PreparedDataset[object], ...] = tuple(
        prepare_columns(
            scope.dataset,
            scope.rules,
            epoch=excel_epoch(scope.dataset),
            limits=admitted,
            evidence_columns=required[scope.dataset.identity.side],
        )
        for scope in scopes
    )
    failed = sum(column.failure_count for prepared in columns for column in prepared.columns)
    evidence = PreparationEvidence(columns, "Not applicable", failed)
    primary = columns[0]
    key = tuple(rule.column for rule in plan.primary.rules if Role.KEY in rule.roles)
    collisions = (
        count_key_collisions(primary, key, excel_epoch(plan.primary.dataset))
        if plan.purpose == "values"
        else 0
    )
    strict: Literal["Pending", "Passed", "Blocked", "Not applicable"] = "Not applicable"
    if plan.strict_pairs:
        strict = "Passed" if _strict_passed(evidence, plan.strict_pairs) else "Blocked"
    return PreparationEvidence(columns, strict, failed, collisions)


def preview_blocked(evidence: PreparationEvidence, policy: PreparationErrorPolicy) -> bool:
    if evidence.strict_check == "Blocked":
        return True
    if policy is PreparationErrorPolicy.CONTINUE:
        return False
    # R07 retains authority for a preserved Excel error on a reconciliation-only key.
    return any(
        int(column.cells["state"].eq(CellState.FAILED.value).sum()) > 0
        or (
            column.rule.conversion is not None
            and Role.COMPARISON in column.rule.roles
            and int(column.cells["state"].eq(CellState.EXCEL_ERROR.value).sum()) > 0
        )
        for dataset in evidence.columns
        for column in dataset.columns
    )
