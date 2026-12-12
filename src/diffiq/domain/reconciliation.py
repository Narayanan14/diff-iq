"""Immutable headless reconciliation result assembled from authoritative evidence."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from time import monotonic
from uuid import UUID

import polars as pl

from diffiq import __version__
from diffiq.domain.acceptance import AcceptanceEvaluation, evaluate_acceptance
from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import RuleResult
from diffiq.domain.execution import (
    ExecutionDiagnostic,
    ExecutionFailure,
    ExecutionPlan,
    ExecutionStage,
    Severity,
)
from diffiq.domain.keyless_matching import KeylessEvidence, reconcile_keyless
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.normalization_prepare import CellState, PreparedDataset
from diffiq.domain.paired_matching import PairedEvidence, reconcile_paired
from diffiq.domain.reconciliation_preparation import PreparationResult
from diffiq.domain.result_metrics import (
    ColumnMetrics,
    RecordMetrics,
    column_metrics,
    record_metrics,
)
from diffiq.domain.result_quality import (
    SchemaResolution,
    SideQuality,
    schema_resolution,
    side_quality,
)


class ReconciliationStatus(StrEnum):
    SUCCESS = "SUCCESS"
    SUCCESS_WITH_WARNINGS = "SUCCESS_WITH_WARNINGS"


@dataclass(frozen=True, slots=True)
class PopulationCounts:
    original: int
    eligible: int
    deduplicated: int
    quality_excluded: int
    matching_conversion_exclusions: int
    prepared_failure_cells: int
    affected_prepared_records: int
    outcomes: tuple[tuple[RecordOutcome, int], ...]


@dataclass(frozen=True, slots=True)
class ReconciliationCounts:
    """Authoritative counts. None represents an inapplicable paired count."""

    source: PopulationCounts
    target: PopulationCounts
    exact_matches: int
    rule_matches: int
    source_only: int
    target_only: int
    compared_pairs: int | None
    mismatch_pairs: int | None
    conversion_error_pairs: int | None


@dataclass(frozen=True, slots=True)
class ResultSummary:
    records: RecordMetrics
    columns: tuple[ColumnMetrics, ...] | None
    source_quality: SideQuality
    target_quality: SideQuality
    schema: SchemaResolution
    acceptance: AcceptanceEvaluation


@dataclass(frozen=True, slots=True)
class ReconciliationResult:
    plan: ExecutionPlan
    preparation: PreparationResult
    started_at: datetime
    duration_seconds: float
    status: ReconciliationStatus
    diagnostics: tuple[ExecutionDiagnostic, ...]
    counts: ReconciliationCounts
    paired: PairedEvidence | None
    keyless: KeylessEvidence | None
    summary: ResultSummary
    application_version: str
    _source_records: pl.DataFrame = field(repr=False)
    _target_records: pl.DataFrame = field(repr=False)

    @property
    def source_records(self) -> pl.DataFrame:
        return self._source_records.clone()

    @property
    def target_records(self) -> pl.DataFrame:
        return self._target_records.clone()

    def explain_cell(self, pair_id: int, column_index: int) -> RuleResult:
        if self.paired is None:
            raise ValueError("Cell evidence is available for paired reconciliation.")
        return self.paired.explain_cell(self.plan, self.preparation, pair_id, column_index)


@dataclass(frozen=True, slots=True)
class ReconciliationAttempt:
    attempt_id: UUID
    stage: ExecutionStage
    diagnostics: tuple[ExecutionDiagnostic, ...]
    failure: ExecutionFailure | None = None
    result: ReconciliationResult | None = None
    preparation: PreparationResult | None = None


def _population(
    records: pl.DataFrame, prepared: PreparedDataset[object]
) -> tuple[PopulationCounts, dict[RecordOutcome, int]]:
    counts = {
        RecordOutcome(outcome): total for outcome, total in records.group_by("outcome").len().rows()
    }
    eligible = int(records["eligible"].sum())
    dedup = counts.get(RecordOutcome.DEDUPLICATED, 0)
    excluded_errors = records.filter(
        ~pl.col("eligible") & (pl.col("outcome") == RecordOutcome.ERROR)
    ).height
    failed_cells = 0
    affected = pl.repeat(False, records.height, dtype=pl.Boolean, eager=True)
    for column in prepared.columns:
        failures = column.cells["state"].is_in([CellState.EXCEL_ERROR, CellState.FAILED])
        failed_cells += int(failures.sum())
        affected = affected | failures
    return PopulationCounts(
        records.height,
        eligible,
        dedup,
        records.height - eligible - dedup,
        excluded_errors,
        failed_cells,
        int(affected.sum()),
        tuple((outcome, counts.get(outcome, 0)) for outcome in RecordOutcome),
    ), counts


def _counts(
    source: pl.DataFrame,
    target: pl.DataFrame,
    paired: PairedEvidence | None,
    preparation: PreparationResult,
) -> ReconciliationCounts:
    left, left_counts = _population(source, preparation.prepared[0])
    right, right_counts = _population(target, preparation.prepared[1])
    exact = left_counts.get(RecordOutcome.EXACT, 0)
    rules = left_counts.get(RecordOutcome.RULES, 0)
    source_only = left_counts.get(RecordOutcome.SOURCE_ONLY, 0)
    target_only = right_counts.get(RecordOutcome.TARGET_ONLY, 0)
    compared, mismatch, errors = None, None, None
    eligible_common = exact + rules
    if paired is not None:
        compared = paired.pairs.height
        mismatch = left_counts.get(RecordOutcome.MISMATCH, 0)
        errors = source.filter(
            pl.col("eligible") & (pl.col("outcome") == RecordOutcome.ERROR)
        ).height
        if (
            compared != eligible_common + mismatch + errors
            or right_counts.get(RecordOutcome.MISMATCH, 0) != mismatch
            or target.filter(pl.col("eligible") & (pl.col("outcome") == RecordOutcome.ERROR)).height
            != errors
        ):
            raise ValueError("Pair classifications do not conserve the compared population.")
        eligible_common = compared
    if (
        right_counts.get(RecordOutcome.EXACT, 0) != exact
        or right_counts.get(RecordOutcome.RULES, 0) != rules
        or left.eligible != eligible_common + source_only
        or right.eligible != eligible_common + target_only
    ):
        raise ValueError("Reconciliation did not conserve the eligible populations.")
    return ReconciliationCounts(
        left, right, exact, rules, source_only, target_only, compared, mismatch, errors
    )


def build_result(
    plan: ExecutionPlan,
    preparation: PreparationResult,
    started_at: datetime,
    start_tick: float,
) -> ReconciliationResult:
    if preparation.failure or any(
        item.severity is Severity.BLOCKING for item in preparation.diagnostics
    ):
        raise ValueError("A successful result requires preparation without blocking diagnostics.")
    paired, keyless = None, None
    if plan.assessment.basis.settings.mode is ComparisonMode.KEYLESS:
        keyless, (source, target) = reconcile_keyless(plan, preparation)
    else:
        paired, (source, target) = reconcile_paired(plan, preparation)
    diagnostics = preparation.diagnostics
    if any(
        RecordOutcome.DUPLICATE_UNRESOLVED in records["outcome"] for records in (source, target)
    ):
        diagnostics = (
            *diagnostics,
            ExecutionDiagnostic(
                ExecutionStage.MATCHING,
                Severity.WARNING,
                "DUPLICATE_UNRESOLVED",
                "At least one duplicate key has ambiguous remaining originals.",
            ),
        )
    counts = _counts(source, target, paired, preparation)
    mode = plan.assessment.basis.settings.mode
    source_quality = side_quality(
        source, preparation.prepared[0], preparation.populations[0], plan.source, mode
    )
    target_quality = side_quality(
        target, preparation.prepared[1], preparation.populations[1], plan.target, mode
    )
    metrics = record_metrics(counts)
    schema = schema_resolution(plan, preparation)
    if not schema.unresolved_count:
        diagnostics = tuple(item for item in diagnostics if item.code != "SCHEMA_DIFFERENCES")
    status = (
        ReconciliationStatus.SUCCESS_WITH_WARNINGS
        if any(item.severity is Severity.WARNING for item in diagnostics)
        else ReconciliationStatus.SUCCESS
    )
    acceptance = evaluate_acceptance(
        plan.assessment.basis.settings.acceptance, metrics, source_quality, target_quality, schema
    )
    summary = ResultSummary(
        metrics,
        None if paired is None else column_metrics(paired, tuple(pair for pair, _ in plan.rules)),
        source_quality,
        target_quality,
        schema,
        acceptance,
    )
    return ReconciliationResult(
        plan,
        preparation,
        started_at,
        monotonic() - start_tick,
        status,
        diagnostics,
        counts,
        paired,
        keyless,
        summary,
        __version__,
        source,
        target,
    )
