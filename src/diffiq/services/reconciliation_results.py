"""Application contracts for one retained, version-bound reconciliation result."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

import polars as pl

from diffiq.domain.comparison import ComparisonMode, ComparisonSettings
from diffiq.domain.comparison_rules import ComparisonRules
from diffiq.domain.dataset import ColumnDescriptor, Dataset, Diagnostic
from diffiq.domain.execution import (
    ExecutionDiagnostic,
    ExecutionFailure,
    ExecutionPlan,
    ExecutionStage,
    Severity,
)
from diffiq.domain.mapping import ColumnPair
from diffiq.domain.normalization import EffectiveRule
from diffiq.domain.reconciliation import (
    ReconciliationCounts,
    ReconciliationResult,
    ReconciliationStatus,
    ResultSummary,
)
from diffiq.domain.schema import SchemaReport
from diffiq.domain.sources import Side, SourceFormat

EvidenceKind = Literal[
    "source_records",
    "target_records",
    "pairs",
    "cells",
    "groups",
    "source_deduplication",
    "target_deduplication",
]


@dataclass(frozen=True, slots=True)
class ExecutionState:
    attempt_id: UUID | None
    stage: ExecutionStage
    status: ExecutionFailure | ReconciliationStatus | None = None
    diagnostics: tuple[ExecutionDiagnostic, ...] = ()


@dataclass(frozen=True, slots=True)
class ResultDataset:
    version: UUID
    side: Side
    format: SourceFormat
    filename: str
    sha256: str
    worksheet: str | None
    columns: tuple[ColumnDescriptor, ...]
    parsing_settings: object
    warnings: tuple[Diagnostic, ...]

    @classmethod
    def of(cls, dataset: Dataset[object]) -> "ResultDataset":
        item = dataset.identity
        return cls(
            item.version,
            item.side,
            item.source_format,
            item.original_filename,
            item.sha256,
            item.worksheet,
            dataset.columns,
            dataset.effective_settings,
            dataset.warnings,
        )


@dataclass(frozen=True, slots=True)
class RetainedResult:
    execution_id: UUID
    status: ReconciliationStatus
    current: bool
    started_at: datetime
    duration_seconds: float
    source: ResultDataset
    target: ResultDataset
    settings: ComparisonSettings
    schema: SchemaReport
    rules: tuple[tuple[ColumnPair, ComparisonRules], ...]
    counts: ReconciliationCounts
    diagnostics: tuple[ExecutionDiagnostic, ...]
    summary: ResultSummary
    application_version: str
    keys: tuple[ColumnPair, ...]
    source_normalization: tuple[EffectiveRule, ...]
    target_normalization: tuple[EffectiveRule, ...]


class InvestigationScope(StrEnum):
    COMPARISON = "comparison"
    EXACT = "exact"
    RULES = "rule_matches"
    MISMATCH = "mismatched_pairs"
    ERROR_PAIRS = "conversion_error_pairs"
    SOURCE_ONLY = "source_only"
    TARGET_ONLY = "target_only"
    QUALITY = "quality_exclusions"
    INVALID_KEYS = "invalid_keys"
    DUPLICATES = "duplicate_issues"
    CONVERSIONS = "conversion_diagnostics"
    DEDUPLICATION = "deduplication_audit"
    COLUMN = "column_mismatches"


@dataclass(frozen=True, slots=True)
class InvestigationIntent:
    execution_id: UUID
    mode: ComparisonMode
    scope: InvestigationScope
    column: ColumnPair | None


@dataclass(frozen=True, slots=True)
class EvidencePage:
    columns: tuple[str, ...]
    rows: tuple[tuple[object, ...], ...]
    total: int


def checked_result_size(result: ReconciliationResult, plan: ExecutionPlan) -> int:
    """Verify the publication boundary and estimate retained buffers conservatively."""
    preparation = result.preparation
    if (
        result.plan is not plan
        or result.summary.records.counts is not result.counts
        or result.summary.acceptance.settings != plan.assessment.basis.settings.acceptance
        or result.summary.schema.original is not plan.schema
        or result.summary.schema.mapping is not plan.mapping
        or preparation.failure is not None
        or not isinstance(result.status, ReconciliationStatus)
        or any(item.severity is Severity.BLOCKING for item in result.diagnostics)
        or preparation.attempt_id != plan.attempt_id
        or len(preparation.prepared) != 2
        or len(preparation.populations) != 2
        or len(preparation.audits) != 2
    ):
        raise ValueError("Result evidence does not belong to this execution.")
    # Width-bounded aggregates and criterion evidence are retained with the execution.
    size = (
        4096
        + 8192 * len(result.summary.columns or ())
        + 512
        * (len(result.summary.source_quality.errors) + len(result.summary.target_quality.errors))
        + 512 * len(result.summary.acceptance.criteria)
    )
    for item, records, prepared, population, audit, counts in zip(
        (plan.source, plan.target),
        (result.source_records, result.target_records),
        preparation.prepared,
        preparation.populations,
        preparation.audits,
        (result.counts.source, result.counts.target),
        strict=True,
    ):
        dataset = item.original
        lineage = dataset.lineage
        if (
            prepared.dataset is not dataset
            or audit.dataset is not dataset
            or population.audit is not audit
            or records.height != counts.original
            or audit.row_count != counts.original
            or not records["record_id"].equals(lineage["record_id"])
            or not records["original_position"].equals(
                pl.int_range(records.height, dtype=records["original_position"].dtype, eager=True)
            )
            or records["outcome"].null_count()
            or records["eligible"].null_count()
            or records["eligible"].sum() != counts.eligible
        ):
            raise ValueError("Result evidence does not account for the pinned originals.")
        size += int(
            dataset.values.estimated_size()
            + lineage.estimated_size()
            + records.estimated_size()
            + audit.estimated_size()
            + population.records.estimated_size()
            + sum(column.cells.estimated_size() for column in prepared.columns)
            + sum(
                frame.estimated_size()
                for frame in (population.keys, population.excluded_keys)
                if frame is not None
            )
        )
    if plan.assessment.basis.settings.mode is ComparisonMode.KEYLESS:
        if (
            result.keyless is None
            or result.paired is not None
            or result.summary.columns is not None
            or result.counts.compared_pairs is not None
        ):
            raise ValueError("Keyless results require complete group evidence.")
        groups = result.keyless.groups
        for records, column, expected in (
            (result.source_records, "source_occurrences", result.counts.source.eligible),
            (result.target_records, "target_occurrences", result.counts.target.eligible),
        ):
            group_ids = records.filter(pl.col("eligible"))["group_id"]
            if (
                groups[column].sum() != expected
                or group_ids.null_count()
                or (group_ids >= groups.height).any()
            ):
                raise ValueError("Keyless contributor evidence is incomplete.")
        size += int(groups.estimated_size())
    else:
        if result.paired is None or result.keyless is not None:
            raise ValueError("Paired results require complete pair and cell evidence.")
        pairs, cells = result.paired.pairs, result.paired.cell_codes
        if (
            pairs.height != result.counts.compared_pairs
            or cells.height != pairs.height
            or cells.width != 1 + len(plan.rules)
            or result.summary.columns is None
            or len(result.summary.columns) != len(plan.rules)
            or any(column.evaluated != pairs.height for column in result.summary.columns)
            or not pairs["pair_id"].equals(cells["pair_id"])
        ):
            raise ValueError("Pair and cell result evidence is incomplete.")
        for side, records in (("source", result.source_records), ("target", result.target_records)):
            refs = records.filter(pl.col("pair_id").is_not_null()).sort("pair_id")
            if (
                not refs["pair_id"].equals(pairs["pair_id"])
                or not refs["record_id"].equals(pairs[f"{side}_record_id"])
                or not refs["original_position"].equals(pairs[f"{side}_position"])
            ):
                raise ValueError("Pair references do not match the pinned originals.")
        size += int(pairs.estimated_size() + cells.estimated_size())
    return size + (result.paired.rule_evidence_bytes if result.paired is not None else 0)


def evidence_page(
    result: ReconciliationResult, kind: EvidenceKind, offset: int, limit: int
) -> EvidencePage:
    if not 0 <= offset or not 1 <= limit <= 100:
        raise ValueError("Select a nonnegative offset and up to 100 rows.")
    if kind in ("source_records", "target_records"):
        source = kind == "source_records"
        frame = result.source_records if source else result.target_records
        item = result.plan.source if source else result.plan.target
        page = frame.slice(offset, limit).hstack(
            item.original.lineage.slice(offset, limit).drop("record_id")
        )
    elif kind in ("source_deduplication", "target_deduplication"):
        audit = result.preparation.audits[0 if kind == "source_deduplication" else 1]
        page = audit.page(offset, limit)
        if page.estimated_size() > 256 * 1024:
            raise ValueError("This evidence page exceeds the display budget. Request fewer rows.")
        return EvidencePage(tuple(page.columns), tuple(page.rows()), audit.row_count)
    else:
        if kind == "groups" and result.keyless is not None:
            frame = result.keyless.groups
        elif kind == "pairs" and result.paired is not None:
            frame = result.paired.pairs
        elif kind == "cells" and result.paired is not None:
            frame = result.paired.cell_codes
        else:
            raise ValueError("This evidence is unavailable in the selected reconciliation mode.")
        page = frame.slice(offset, limit)
    if page.estimated_size() > 256 * 1024:
        raise ValueError("This evidence page exceeds the display budget. Request fewer rows.")
    return EvidencePage(tuple(page.columns), tuple(page.rows()), frame.height)
