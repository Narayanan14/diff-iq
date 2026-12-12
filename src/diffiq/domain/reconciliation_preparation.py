"""Source-independent, full-population preparation before reconciliation matching."""

from dataclasses import dataclass, field, replace
from enum import StrEnum
from uuid import UUID

import polars as pl

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_operands import TEMPORAL, Domain, semantic_column
from diffiq.domain.comparison_rules import validate_rules
from diffiq.domain.dataset import Dataset
from diffiq.domain.deduplication import (
    DeduplicationAudit,
    PreparationPending,
    prepare_deduplication,
)
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
    duplicate_work_bytes,
)
from diffiq.domain.execution import (
    ExecutionDiagnostic,
    ExecutionFailure,
    ExecutionInput,
    ExecutionPlan,
    ExecutionStage,
    Severity,
)
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.normalization import EffectiveRule, Role
from diffiq.domain.normalization_operands import deduplication_operands
from diffiq.domain.normalization_prepare import (
    CellState,
    PreparedDataset,
    column_preparation_bytes,
    prepare_columns,
)
from diffiq.domain.sources import Side


class PreparationDisposition(StrEnum):
    DEDUPLICATED = "DEDUPLICATED"
    INVALID_KEY = "INVALID_KEY"
    KEY_CONVERSION_ERROR = "KEY_CONVERSION_ERROR"
    SIGNATURE_CONVERSION_ERROR = "SIGNATURE_CONVERSION_ERROR"
    DUPLICATE_EXCLUDED = "DUPLICATE_EXCLUDED"
    PENDING_MATCH = "PENDING_MATCH"


@dataclass(frozen=True, slots=True)
class PreparedPopulation:
    audit: DeduplicationAudit[object]
    _records: pl.DataFrame = field(repr=False)
    _keys: pl.DataFrame | None = field(repr=False)
    normalization_collisions: int
    _excluded_keys: pl.DataFrame | None = field(default=None, repr=False)

    @property
    def records(self) -> pl.DataFrame:
        """One row per original, in ingested order, including originals removed in preparation."""
        return self._records.clone()

    @property
    def keys(self) -> pl.DataFrame | None:
        """Exact normalized key candidates, keyed by original record ID."""
        return self._keys.clone() if self._keys is not None else None

    @property
    def excluded_keys(self) -> pl.DataFrame | None:
        """Keep exact group membership for conclusive duplicate exclusions."""
        return self._excluded_keys.clone() if self._excluded_keys is not None else None


@dataclass(frozen=True, slots=True)
class PreparationResult:
    attempt_id: UUID
    stage: ExecutionStage
    diagnostics: tuple[ExecutionDiagnostic, ...]
    failure: ExecutionFailure | None = None
    prepared: tuple[PreparedDataset[object], ...] = ()
    audits: tuple[DeduplicationAudit[object], ...] = ()
    populations: tuple[PreparedPopulation, ...] = ()


def reconciliation_preparation_cost[Options](
    dataset: Dataset[Options],
    rules: tuple[EffectiveRule, ...],
    deduplication: DeduplicationConfig,
    *,
    mode: ComparisonMode,
) -> tuple[int, int]:
    """Estimate one side's pinned buffers, preparation and matching evidence."""
    values = dataset.values
    rows = dataset.row_count
    work = int(values.estimated_size() + dataset.lineage.estimated_size()) + 512 * rows
    active = tuple(rule for rule in rules if rule.roles)
    for rule in active:
        column = values[rule.column.internal_id]
        size = int(column.estimated_size())
        work += column_preparation_bytes(column, rule)
        if rule.changes_values:
            # Allow transformed projections to coexist with comparison tokens.
            factor = 16 if rule.string.unicode else 12
            work += factor * size + 512 * rows
        else:
            # Allow equality tokens, gathers and compact cell outcomes.
            work += 2 * size + 24 * rows
        if mode is ComparisonMode.KEYLESS and Role.COMPARISON in rule.roles:
            work += 2 * size + 24 * rows  # Signatures coexist across all compared columns.
    width = len(active)
    config = deduplication.effective
    if config.enabled:
        names = [item.internal_id for item in config.key]
        names.extend(item.column.internal_id for item in config.order)
        if config.basis is DuplicateBasis.EXACT:
            names = values.columns
            width = values.width
        work += duplicate_work_bytes(values.select(list(dict.fromkeys(names))))
    return work, rows * width


def _notice(
    stage: ExecutionStage,
    severity: Severity,
    code: str,
    message: str,
    side: Side | None = None,
    column_id: str | None = None,
) -> ExecutionDiagnostic:
    return ExecutionDiagnostic(stage, severity, code, message, side, column_id)


def _failed(result: PreparationResult) -> bool:
    return any(item.severity is Severity.BLOCKING for item in result.diagnostics)


def _prepare_input(item: ExecutionInput, plan: ExecutionPlan) -> PreparedDataset[object]:
    return prepare_columns(
        item.original,
        item.normalization,
        epoch=item.epoch,
        limits=plan.limits,
        evidence_columns=frozenset(rule.column.internal_id for rule in item.normalization),
    )


def _conversion_diagnostics(
    prepared: PreparedDataset[object],
    strict: bool,
) -> tuple[ExecutionDiagnostic, ...]:
    diagnostics = []
    side = prepared.dataset.identity.side
    for column in prepared.columns:
        states = column.cells["state"]
        for state in (CellState.FAILED, CellState.EXCEL_ERROR):
            if state not in states:
                continue
            blocked = strict and (state is CellState.FAILED or Role.COMPARISON in column.rule.roles)
            diagnostics.append(
                _notice(
                    ExecutionStage.CONVERSION,
                    Severity.BLOCKING if blocked else Severity.WARNING,
                    state.value,
                    "Inspect the original values and preparation diagnostics.",
                    side,
                    column.rule.column.internal_id,
                )
            )
    return tuple(diagnostics)


def _domains(values: pl.Series) -> set[str]:
    return set(values.drop_nulls().str.extract(r"^([^:]+):", 1).unique())


def _domain_tokens(
    prepared: PreparedDataset[object], column: ColumnBinding, item: ExecutionInput
) -> pl.Series:
    return semantic_column(prepared, column, item.epoch)["normalized"]


def _strict_compatibility(
    plan: ExecutionPlan, source: PreparedDataset[object], target: PreparedDataset[object]
) -> tuple[ExecutionDiagnostic, ...]:
    diagnostics = []
    for check in plan.required_conversions:
        left = source.column(check.pair.source.internal_id)
        right = target.column(check.pair.target.internal_id)
        assert left is not None and right is not None
        incompatible = (
            (check.source_conversion and left.failure_count > 0)
            or (check.target_conversion and right.failure_count > 0)
            or len(
                _domains(_domain_tokens(source, check.pair.source, plan.source))
                | _domains(_domain_tokens(target, check.pair.target, plan.target))
            )
            > 1
        )
        if incompatible:
            diagnostics.append(
                _notice(
                    ExecutionStage.CONVERSION,
                    Severity.BLOCKING,
                    "STRICT_SCHEMA_CONVERSION_FAILED",
                    f"Required compatible preparation failed for {check.pair.source.label} / "
                    f"{check.pair.target.label}.",
                )
            )
    return tuple(diagnostics)


def _deduplicate(
    plan: ExecutionPlan,
    prepared: PreparedDataset[object],
    item: ExecutionInput,
) -> DeduplicationAudit[object]:
    settings = plan.assessment.basis.settings.duplicates
    config = settings.for_side(item.original.identity.side).effective
    working = deduplication_operands(prepared, config, item.epoch) if config.enabled else None
    return prepare_deduplication(
        item.original,
        config,
        settings.errors,
        epoch=item.epoch,
        working=working,
    )


def _population(
    plan: ExecutionPlan,
    prepared: PreparedDataset[object],
    audit: DeduplicationAudit[object],
    item: ExecutionInput,
) -> PreparedPopulation:
    records = audit.preparation_membership()
    keys: pl.DataFrame | None = None
    collisions = 0
    reason = pl.lit(PreparationDisposition.PENDING_MATCH.value)
    if plan.keys:
        bindings = [
            pair.source if item.original.identity.side is Side.SOURCE else pair.target
            for pair in plan.keys
        ]
        key_names = [f"key_{index}" for index in range(len(bindings))]
        original_names = [f"original_{index}" for index in range(len(bindings))]
        columns = [semantic_column(prepared, column, item.epoch) for column in bindings]
        normalized = pl.DataFrame(
            [
                column["normalized"].rename(name)
                for name, column in zip(key_names, columns, strict=True)
            ]
        )
        originals = pl.DataFrame(
            [
                column["original"].rename(name)
                for name, column in zip(original_names, columns, strict=True)
            ]
        )
        collisions = (
            normalized.hstack(originals)
            .drop_nulls()
            .group_by(key_names)
            .agg(pl.struct(original_names).n_unique().alias("original_count"))
            .filter(pl.col("original_count") > 1)
            .height
        )
        key_failures = (
            pl.DataFrame(
                [
                    (column["state"] == CellState.FAILED).alias(name)
                    for name, column in zip(key_names, columns, strict=True)
                ]
            )
            .select(pl.any_horizontal(pl.all()))
            .to_series()
        )
        invalid_keys = normalized.select(pl.any_horizontal(pl.all().is_null())).to_series()
        order = records["original_position"]
        reason = (
            pl.when(key_failures.gather(order))
            .then(pl.lit(PreparationDisposition.KEY_CONVERSION_ERROR.value))
            .when(invalid_keys.gather(order))
            .then(pl.lit(PreparationDisposition.INVALID_KEY.value))
            .otherwise(reason)
        )
        keys = records.select("record_id").hstack(normalized[order])
    elif plan.assessment.basis.settings.mode is ComparisonMode.KEYLESS:
        failures = [
            column.cells["state"]
            .is_in([CellState.FAILED, CellState.EXCEL_ERROR])
            .alias(column.rule.column.internal_id)
            for column in prepared.columns
            if Role.COMPARISON in column.rule.roles
        ]
        failed = pl.DataFrame(failures).select(pl.any_horizontal(pl.all())).to_series()
        reason = (
            pl.when(failed.gather(records["original_position"]))
            .then(pl.lit(PreparationDisposition.SIGNATURE_CONVERSION_ERROR.value))
            .otherwise(reason)
        )
    records = records.with_columns(
        pl.when(pl.col("removed"))
        .then(pl.lit(PreparationDisposition.DEDUPLICATED.value))
        .otherwise(reason)
        .alias("disposition")
    )
    if keys is not None:
        keys = keys.filter(records["disposition"] == PreparationDisposition.PENDING_MATCH)
    return PreparedPopulation(audit, records, keys, collisions)


def _actual_compatibility(
    plan: ExecutionPlan,
    prepared: tuple[PreparedDataset[object], PreparedDataset[object]],
    populations: tuple[PreparedPopulation, PreparedPopulation],
) -> tuple[ExecutionDiagnostic, ...]:
    diagnostics = []
    surviving_positions = tuple(
        item.records.filter(~pl.col("removed"))["original_position"] for item in populations
    )
    for pair, rules in plan.rules:
        domains = []
        for original, survivors, binding, item in zip(
            prepared,
            surviving_positions,
            (pair.source, pair.target),
            (plan.source, plan.target),
            strict=True,
        ):
            domains.append(_domains(_domain_tokens(original, binding, item).gather(survivors)))
        left, right = domains
        combined = left | right
        try:
            if left & TEMPORAL and right & TEMPORAL and len(combined & TEMPORAL) > 1:
                raise ValueError("Configure explicit compatible temporal domains.")
            validate_rules(
                rules,
                numeric=combined <= {Domain.NUMBER},
                temporal=combined <= TEMPORAL,
                date=Domain.DATE in combined,
                keyless=plan.assessment.basis.settings.mode is ComparisonMode.KEYLESS,
            )
        except ValueError as error:
            diagnostics.append(
                _notice(
                    ExecutionStage.MATCHING_INPUTS,
                    Severity.BLOCKING,
                    "INCOMPATIBLE_PREPARED_DOMAIN",
                    f"{pair.source.label} / {pair.target.label}: {error}",
                )
            )
    if plan.keys:
        source, target = (population.keys for population in populations)
        assert source is not None and target is not None
        for name, pair in zip(source.columns[1:], plan.keys, strict=True):
            if len(_domains(source[name]) | _domains(target[name])) > 1:
                diagnostics.append(
                    _notice(
                        ExecutionStage.MATCHING_INPUTS,
                        Severity.BLOCKING,
                        "INCOMPATIBLE_KEY_DOMAIN",
                        f"Prepare compatible key domains for {pair.source.label} / {pair.target.label}.",
                    )
                )
    return tuple(diagnostics)


def _key_policy(
    plan: ExecutionPlan,
    populations: tuple[PreparedPopulation, PreparedPopulation],
) -> tuple[tuple[PreparedPopulation, PreparedPopulation], tuple[ExecutionDiagnostic, ...]]:
    if not plan.keys:
        return populations, ()
    diagnostics = []
    stage = ExecutionStage.MATCHING_INPUTS
    settings = plan.assessment.basis.settings
    dup_policy = settings.duplicates.residual
    source, target = (item.keys for item in populations)
    assert source is not None and target is not None
    names = source.columns[1:]
    duplicates = pl.concat(
        [
            keys.group_by(names).len().filter(pl.col("len") > 1).select(names)
            for keys in (source, target)
        ]
    ).unique()
    for item in populations:
        if PreparationDisposition.INVALID_KEY in item.records["disposition"]:
            blocked = settings.key.invalid_policy is InvalidKeyPolicy.STRICT
            diagnostics.append(
                _notice(
                    stage,
                    Severity.BLOCKING if blocked else Severity.WARNING,
                    "INVALID_KEY",
                    "At least one surviving record has a null or typed Excel error in its key.",
                    item.audit.dataset.identity.side,
                )
            )
    if duplicates.is_empty():
        return populations, tuple(diagnostics)
    if dup_policy is ResidualDuplicatePolicy.STRICT:
        diagnostics.append(
            _notice(
                stage,
                Severity.BLOCKING,
                "DUPLICATE_KEY",
                "Duplicate reconciliation keys remain.",
            )
        )
    if dup_policy is not ResidualDuplicatePolicy.EXCLUDE:
        return populations, tuple(diagnostics)
    diagnostics.append(
        _notice(
            stage,
            Severity.WARNING,
            "DUPLICATE_EXCLUDED",
            "Exclude keys duplicated on either side.",
        )
    )

    def exclude(population: PreparedPopulation, keys: pl.DataFrame) -> PreparedPopulation:
        excluded = keys.join(duplicates, on=names, how="semi", maintain_order="left")
        return replace(
            population,
            _records=population.records.with_columns(
                pl.when(pl.col("record_id").is_in(excluded["record_id"].implode()))
                .then(pl.lit(PreparationDisposition.DUPLICATE_EXCLUDED.value))
                .otherwise(pl.col("disposition"))
                .alias("disposition")
            ),
            _keys=keys.join(duplicates, on=names, how="anti", maintain_order="left"),
            _excluded_keys=excluded,
        )

    return (exclude(populations[0], source), exclude(populations[1], target)), tuple(diagnostics)


def prepare_reconciliation(plan: ExecutionPlan) -> PreparationResult:
    """Build match-ready populations only after the mandatory preparation gate passes."""
    settings = plan.assessment.basis.settings
    inputs = plan.source, plan.target
    source, target = prepared = (
        _prepare_input(plan.source, plan),
        _prepare_input(plan.target, plan),
    )
    strict = settings.duplicates.errors is PreparationErrorPolicy.STRICT
    checks = tuple(item for side in prepared for item in _conversion_diagnostics(side, strict))
    checks += _strict_compatibility(plan, source, target)
    result = PreparationResult(
        plan.attempt_id, ExecutionStage.CONVERSION, (*plan.diagnostics, *checks), prepared=prepared
    )
    if _failed(result):
        return replace(result, failure=ExecutionFailure.VALIDATION_FAILED)

    audits = []
    checks_list = []
    for side, item in zip(prepared, inputs, strict=True):
        try:
            audit = _deduplicate(plan, side, item)
        except PreparationPending as error:
            checks_list.append(
                _notice(
                    ExecutionStage.DEDUPLICATION,
                    Severity.BLOCKING,
                    "INCOMPATIBLE_DEDUPLICATION_ORDER",
                    str(error),
                    item.original.identity.side,
                )
            )
            continue
        audits.append(audit)
        if audit.blocked or audit.unresolved_groups or audit.has_input_issues():
            checks_list.append(
                _notice(
                    ExecutionStage.DEDUPLICATION,
                    Severity.BLOCKING if audit.blocked else Severity.WARNING,
                    "DEDUPLICATION_ISSUES",
                    "Inspect unresolved deduplication and input diagnostics.",
                    item.original.identity.side,
                )
            )
        if audit.removed and settings.mode is ComparisonMode.ROW_POSITION:
            checks_list.append(
                _notice(
                    ExecutionStage.DEDUPLICATION,
                    Severity.WARNING,
                    "POSITIONAL_ALIGNMENT",
                    "Deduplication changed the surviving positional population.",
                    item.original.identity.side,
                )
            )
    result = replace(
        result,
        stage=ExecutionStage.DEDUPLICATION,
        audits=tuple(audits),
        diagnostics=(*result.diagnostics, *checks_list),
    )
    if _failed(result):
        return replace(result, failure=ExecutionFailure.VALIDATION_FAILED)

    populations = (
        _population(plan, source, audits[0], plan.source),
        _population(plan, target, audits[1], plan.target),
    )
    actual = _actual_compatibility(plan, prepared, populations)
    populations, policies = _key_policy(plan, populations)
    result = replace(
        result,
        stage=ExecutionStage.MATCHING_INPUTS,
        diagnostics=(*result.diagnostics, *actual, *policies),
    )
    if _failed(result):
        return replace(result, failure=ExecutionFailure.VALIDATION_FAILED)
    for population in populations:
        records = population.records
        if (
            records.height != population.audit.dataset.row_count
            or records["record_id"].n_unique() != records.height
            or records["removed"].sum() != population.audit.removed
        ):
            raise ValueError("Preparation did not conserve the original population.")
    return replace(result, populations=populations)
