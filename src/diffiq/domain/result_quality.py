"""Stage-aware aggregates from original-side dispositions and pinned evidence."""

from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass

import polars as pl

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_operands import semantic_column
from diffiq.domain.dataset import ValueKind
from diffiq.domain.deduplication import DeduplicationAudit
from diffiq.domain.execution import ExecutionInput, ExecutionPlan
from diffiq.domain.mapping import ColumnPair, MappingReport
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.normalization import Role
from diffiq.domain.normalization_prepare import CellState, PreparedDataset
from diffiq.domain.reconciliation_preparation import (
    PreparationDisposition,
    PreparationResult,
    PreparedPopulation,
)
from diffiq.domain.result_metrics import DuplicateCounts, duplicate_counts
from diffiq.domain.schema import SchemaReport, TypeFinding
from diffiq.domain.sources import SourceFormat


@dataclass(frozen=True, slots=True)
class ErrorBucket:
    role: Role | None
    kind: CellState
    disposition: str
    primary_role: bool
    occurrences: int
    affected_records: int


@dataclass(frozen=True, slots=True)
class SideQuality:
    invalid_keys: int
    key_conversion_exclusions: int
    signature_conversion_exclusions: int
    duplicate_exclusions: int
    unresolved_duplicate_records: int
    prepared_duplicates: DuplicateCounts | None
    unresolved_duplicates: DuplicateCounts | None
    normalization_collisions: int | None
    deduplication_duplicates: DuplicateCounts | None
    unresolved_deduplication_groups: int
    deduplication_input_issue_records: int
    errors: tuple[ErrorBucket, ...]
    active_error_cells: int
    active_error_records: int
    secondary_error_cells: int
    secondary_error_records: int
    excel_error_cells: int
    excel_error_records: int
    primary_excel_error_records: int
    secondary_excel_error_cells: int
    secondary_excel_error_records: int


@dataclass(frozen=True, slots=True)
class SchemaResolution:
    original: SchemaReport
    mapping: MappingReport
    resolved_types: tuple[ColumnPair, ...]
    unresolved_types: tuple[tuple[ColumnPair, TypeFinding], ...]

    @property
    def unresolved_count(self) -> int:
        return len(self.mapping.unresolved) + len(self.unresolved_types)


def schema_resolution(plan: ExecutionPlan, prep: PreparationResult) -> SchemaResolution:
    active = {pair for pair, _ in plan.rules} | set(plan.keys)
    resolved = []
    unresolved = []
    required = {check.pair for check in plan.required_conversions}
    for pair, finding in plan.mapping.type_findings:
        if pair not in active or finding not in (TypeFinding.DIFFERENT, TypeFinding.MIXED):
            continue
        if pair in required or _compatible_conversion(plan, prep, pair):
            resolved.append(pair)
        else:
            unresolved.append((pair, finding))
    return SchemaResolution(plan.schema, plan.mapping, tuple(resolved), tuple(unresolved))


def _compatible_conversion(plan: ExecutionPlan, prep: PreparationResult, pair: ColumnPair) -> bool:
    domains = []
    converted = False
    for dataset, item, binding in zip(
        prep.prepared, (plan.source, plan.target), (pair.source, pair.target), strict=True
    ):
        column = dataset.column(binding.internal_id)
        if column is None or column.failure_count:
            return False
        converted |= column.rule.conversion is not None
        tokens = semantic_column(dataset, binding, item.epoch)["normalized"]
        domains.append(set(tokens.drop_nulls().str.extract(r"^([^:]+):", 1).unique()))
    return converted and bool(domains[0]) and domains[0] == domains[1] and len(domains[0]) == 1


def _key_duplicates(
    population: PreparedPopulation, records: pl.DataFrame
) -> tuple[DuplicateCounts | None, DuplicateCounts | None]:
    keys = population.keys
    if keys is None:
        return None, None
    excluded = population.excluded_keys
    residual = keys.join(
        records.filter(pl.col("outcome") == RecordOutcome.DUPLICATE_UNRESOLVED).select("record_id"),
        on="record_id",
        how="semi",
    )
    names = keys.columns[1:]
    prepared = keys if excluded is None else pl.concat((keys, excluded))
    # A key with one unresolved member on this side may be duplicated on the other side.
    residual_sizes = residual.group_by(names).len()["len"]
    residual_members = int(residual_sizes.sum())
    return (
        duplicate_counts(prepared.group_by(names).len()["len"]),
        DuplicateCounts(
            len(residual_sizes), residual_members, residual_members - len(residual_sizes)
        ),
    )


def _deduplication_counts(audit: DeduplicationAudit[object]) -> tuple[DuplicateCounts | None, int]:
    if not audit.config.enabled:
        return None, 0
    return duplicate_counts(audit.group_sizes()), audit.input_issue_count()


def is_primary_error(role: Role, kind: CellState, mode: ComparisonMode, disposition: str) -> bool:
    if role is Role.KEY:
        return disposition == (
            PreparationDisposition.INVALID_KEY
            if kind is CellState.EXCEL_ERROR
            else PreparationDisposition.KEY_CONVERSION_ERROR
        )
    if role is Role.COMPARISON:
        if mode is ComparisonMode.KEYLESS:
            return disposition == PreparationDisposition.SIGNATURE_CONVERSION_ERROR
        return disposition == "RETAINED_ERROR_PAIR"
    return False


def _error_states(
    prepared: PreparedDataset[object], item: ExecutionInput
) -> Iterator[tuple[pl.Series, frozenset[Role]]]:
    for column in prepared.columns:
        yield column.cells["state"], frozenset(column.rule.roles)
    if item.original.identity.source_format is SourceFormat.EXCEL:
        active = {column.rule.column.internal_id for column in prepared.columns}
        values = item.original.values
        for name in values.columns:
            if name not in active:
                errors = (
                    values[name].struct.field("kind").eq(ValueKind.EXCEL_ERROR).fill_null(False)
                )
                if errors.any():
                    yield (
                        errors.replace_strict({True: CellState.EXCEL_ERROR.value, False: ""}),
                        frozenset(),
                    )


def side_quality(
    records: pl.DataFrame,
    prepared: PreparedDataset[object],
    population: PreparedPopulation,
    item: ExecutionInput,
    mode: ComparisonMode,
) -> SideQuality:
    dispositions = records.select(
        pl.when(pl.col("disposition") != PreparationDisposition.PENDING_MATCH)
        .then(pl.col("disposition"))
        .when(pl.col("outcome") == RecordOutcome.ERROR)
        .then(pl.lit("RETAINED_ERROR_PAIR"))
        .otherwise(pl.col("outcome").cast(pl.String))
        .alias("disposition")
    )["disposition"]
    totals = Counter(dispositions)
    empty = pl.repeat(False, records.height, dtype=pl.Boolean, eager=True)
    active_records = secondary_records = excel_records = primary_excel = secondary_excel = empty
    active_cells = secondary_cells = excel_cells = secondary_excel_cells = 0
    masks: dict[tuple[Role | None, CellState, str, bool], pl.Series] = {}
    occurrences: Counter[tuple[Role | None, CellState, str, bool]] = Counter()
    for states, roles in _error_states(prepared, item):
        for kind in (CellState.FAILED, CellState.EXCEL_ERROR):
            failed = states.eq(kind)
            count = int(failed.sum())
            if not count:
                continue
            if roles:
                active_cells += count
                active_records = active_records | failed
            primary = empty
            for disposition in dispositions.filter(failed).unique().sort():
                affected = failed & dispositions.eq(disposition)
                for role in sorted(roles) if roles else (None,):
                    determined = role is not None and is_primary_error(
                        role, kind, mode, disposition
                    )
                    key = role, kind, disposition, determined
                    masks[key] = masks.get(key, empty) | affected
                    occurrences[key] += int(affected.sum())
                    if determined:
                        primary = primary | affected
            secondary = failed & ~primary
            secondary_records = secondary_records | secondary
            secondary_cells += int(secondary.sum())
            if kind is CellState.EXCEL_ERROR:
                excel_cells += count
                excel_records = excel_records | failed
                primary_excel = primary_excel | primary
                secondary_excel = secondary_excel | secondary
                secondary_excel_cells += int(secondary.sum())

    prepared_duplicates, unresolved_duplicates = _key_duplicates(population, records)
    dedup_groups, dedup_issues = _deduplication_counts(population.audit)
    return SideQuality(
        totals[PreparationDisposition.INVALID_KEY],
        totals[PreparationDisposition.KEY_CONVERSION_ERROR],
        totals[PreparationDisposition.SIGNATURE_CONVERSION_ERROR],
        totals[PreparationDisposition.DUPLICATE_EXCLUDED],
        totals[RecordOutcome.DUPLICATE_UNRESOLVED],
        prepared_duplicates,
        unresolved_duplicates,
        population.normalization_collisions if prepared_duplicates is not None else None,
        dedup_groups,
        population.audit.unresolved_groups,
        dedup_issues,
        tuple(ErrorBucket(*key, occurrences[key], int(mask.sum())) for key, mask in masks.items()),
        active_cells,
        int(active_records.sum()),
        secondary_cells,
        int(secondary_records.sum()),
        excel_cells,
        int(excel_records.sum()),
        int(primary_excel.sum()),
        secondary_excel_cells,
        int(secondary_excel.sum()),
    )
