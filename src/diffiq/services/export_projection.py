"""Plan ordered report sections over one retained reconciliation result."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime
from fractions import Fraction
from functools import partial
from uuid import UUID

import polars as pl

from diffiq.domain.comparison import ComparisonMode, ComparisonSettings
from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.comparison_operands import ComparisonOperand, Domain, SemanticValue
from diffiq.domain.comparison_rules import ComparisonRules
from diffiq.domain.dataset import Dataset, RecordLocation
from diffiq.domain.mapping import ColumnBinding, ColumnPair, MappingReport
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.normalization import EffectiveRule, Role
from diffiq.domain.normalization_prepare import CellState
from diffiq.domain.paired_matching import CELL_OUTCOMES, AppliedRuleFacts
from diffiq.domain.profiling import OriginalValue
from diffiq.domain.reconciliation import ReconciliationResult, ReconciliationStatus
from diffiq.domain.result_metrics import Metric
from diffiq.domain.result_quality import is_primary_error
from diffiq.domain.sources import Side, SourceFormat
from diffiq.services.export_settings import (
    DETAIL,
    ExportIntent,
    ExportSettings,
    RecordLayout,
    ReportFormat,
    ReportSection,
    ReportType,
    SectionQuery,
    Values,
    applicable_sections,
)
from diffiq.services.ingestion_contracts import (
    EffectiveDelimitedSettings,
    EffectiveExcelSettings,
    ExcelSettings,
)
from diffiq.services.investigation_evidence import (
    RecordRef,
    cell_location_at,
    ledger,
    reference_at,
    side_index,
)
from diffiq.services.investigation_originals import (
    DiagnosticQuery,
    DuplicateQuery,
    DuplicateStatus,
    OccurrenceQuery,
    OccurrenceView,
    OriginalQuery,
    OriginalView,
    _decision,
    _key_issues,
    diagnostic_relations,
    duplicate_relation,
    occurrence_relation,
    original_relation,
)
from diffiq.services.investigation_pairs import (
    PairQuery,
    PairView,
    cell_projection_refs,
    mapping_indices,
    operand,
    pair_projection_ids,
    record_projection_ids,
)
from diffiq.services.investigation_queries import _keys

_SIDES = (Side.SOURCE, Side.TARGET)


class ProjectionLimitError(ValueError):
    """The report scope exceeds a configured planning safeguard."""


@dataclass(frozen=True, slots=True)
class Coverage:
    available: int
    filtered: int
    selected: int
    limit: int | None
    detail: bool = True

    @property
    def excluded(self) -> int:
        return self.filtered - self.selected

    @property
    def complete(self) -> bool:
        return self.excluded == 0

    @property
    def percentage(self) -> Metric:
        if not self.detail:
            return Metric.inapplicable(
                "Detail coverage applies to record, cell and group sections."
            )
        return Metric.percent(self.selected, self.filtered, "filtered entries")


@dataclass(frozen=True, slots=True)
class ReportDataset:
    version: UUID
    side: Side
    format: SourceFormat
    filename: str
    worksheet: str | None
    checksum: str
    rows: int
    columns: int


@dataclass(frozen=True, slots=True)
class ExcelParsingSnapshot:
    settings: ExcelSettings
    epoch: str


@dataclass(frozen=True, slots=True)
class AppliedConfiguration:
    settings: ComparisonSettings
    parsing: tuple[EffectiveDelimitedSettings | ExcelParsingSnapshot, ...]
    mapping: MappingReport
    keys: tuple[ColumnPair, ...]
    normalization: tuple[tuple[EffectiveRule, ...], ...]
    rules: tuple[tuple[ColumnPair, ComparisonRules], ...]


@dataclass(frozen=True, slots=True)
class ReportMetadata:
    execution_id: UUID
    version: str
    executed_at: datetime
    elapsed_seconds: float
    status: ReconciliationStatus
    datasets: tuple[ReportDataset, ...]
    comparison_mode: ComparisonMode
    schema_policy: str
    acceptance_policy: str
    verdict: str
    warnings: tuple[str, ...]
    settings: ExportSettings
    report_type: ReportType


@dataclass(frozen=True, slots=True)
class FieldValue:
    column: ColumnBinding
    original: OriginalValue | None
    prepared: SemanticValue | None
    prepared_text: str | None
    state: CellState
    reason: str | None
    normalization: EffectiveRule | None

    @classmethod
    def of(cls, item: ComparisonOperand, values: Values) -> "FieldValue":
        return cls(
            item.column,
            item.original if values is not Values.PREPARED else None,
            item.normalized if values is not Values.ORIGINAL else None,
            item.prepared_value if values is not Values.ORIGINAL else None,
            item.state,
            item.reason,
            item.normalization,
        )


@dataclass(frozen=True, slots=True)
class ReportOriginal:
    values: tuple[FieldValue, ...]
    keys: tuple[FieldValue, ...]
    outcome: RecordOutcome
    reference: RecordRef
    working_row: int | None
    disposition: str
    pair_id: int | None
    group_id: int | None
    audit: object = None
    key_issues: tuple[object, ...] = ()


@dataclass(frozen=True, slots=True)
class ReportPair:
    source: ReportOriginal
    target: ReportOriginal
    outcome: RecordOutcome
    pair_id: int
    basis: str
    mismatch_columns: tuple[ColumnPair, ...]
    error_cells: int


@dataclass(frozen=True, slots=True)
class ReportCell:
    source: FieldValue
    target: FieldValue
    outcome: Outcome
    rules: ComparisonRules
    facts: AppliedRuleFacts
    signed_difference: Fraction | None
    relative_percent: Fraction | None
    difference_unit: str | None
    pair: ReportPair
    source_location: RecordLocation
    target_location: RecordLocation


@dataclass(frozen=True, slots=True)
class ReportDiagnostic:
    value: FieldValue
    original: ReportOriginal
    expected_type: str | None
    location: RecordLocation
    primary_roles: tuple[Role, ...]


@dataclass(frozen=True, slots=True)
class GroupEntry:
    group_id: int
    summary: tuple[tuple[str, object], ...]
    signature: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Contributor:
    group_id: int
    original: ReportOriginal


@dataclass(frozen=True, slots=True)
class SectionPreview:
    section: ReportSection
    entries: Coverage
    contributors: Coverage | None = None
    group_counts: tuple[tuple[int, int, int, int], ...] = ()
    query: SectionQuery | None = None


@dataclass(frozen=True, slots=True)
class ReportPreview:
    metadata: ReportMetadata
    sections: tuple[SectionPreview, ...]
    projection_bytes: int
    columns: tuple[tuple[ColumnBinding, ...], ...] = ()
    mappings: tuple[ColumnPair, ...] = ()
    keys: tuple[ColumnPair, ...] = ()

    def expected_counts(self) -> tuple[tuple[ReportSection, int, int], ...]:
        return tuple(
            (
                item.section,
                item.entries.selected,
                item.contributors.selected if item.contributors else 0,
            )
            for item in self.sections
        )


@dataclass(frozen=True, slots=True)
class _Section:
    preview: SectionPreview
    rows: pl.DataFrame = field(default_factory=pl.DataFrame, repr=False)
    members: pl.DataFrame = field(default_factory=pl.DataFrame, repr=False)
    aggregate: object = None


@dataclass(frozen=True, slots=True)
class ResolvedReport:
    preview: ReportPreview
    _result: ReconciliationResult = field(repr=False)
    _sections: tuple[_Section, ...] = field(repr=False)
    _working: tuple[pl.Series, ...] = field(repr=False)

    def batches(
        self, section: ReportSection, *, contributors: bool = False, batch_size: int = 16
    ) -> Iterator[tuple[object, ...]]:
        if not 1 <= batch_size <= 64:
            raise ValueError("Select a writer batch size between 1 and 64.")
        part = next((item for item in self._sections if item.preview.section is section), None)
        if part is None:
            raise ValueError("Select an included section.")
        if section not in DETAIL:
            if not contributors:
                yield (part.aggregate,)
            return
        rows = part.members if contributors else part.rows
        settings = self.preview.metadata.settings
        for offset in range(0, rows.height, batch_size):
            yield tuple(
                self._hydrate(section, row, settings, contributors)
                for row in rows.slice(offset, batch_size).iter_rows(named=True)
            )

    def _hydrate(
        self,
        section: ReportSection,
        row: dict[str, object],
        settings: ExportSettings,
        contributor: bool,
    ) -> object:
        result = self._result
        original = partial(_original, result, settings=settings, working=self._working)
        if contributor:
            return Contributor(_number(row, "report_group"), original(row))
        if "report_group" in row:
            gid = _number(row, "report_group")
            signature: tuple[str, ...] = ()
            if result.keyless is not None:
                signature = tuple(
                    str(result.keyless.groups[f"signature_{index}"][_number(row, "group_id")])
                    for index in range(len(result.plan.rules))
                )
            return GroupEntry(gid, tuple(row.items()), signature)
        if (
            section
            in (
                ReportSection.RECORDS,
                ReportSection.MISMATCHES,
                ReportSection.CELLS,
                ReportSection.RULE_MATCHES,
                ReportSection.ERROR_PAIR_CELLS,
                ReportSection.EVALUATED_CELLS,
            )
            and result.paired is not None
        ):
            pair_id = _number(row, "pair_id")
            is_cell = "mapping" in row
            include_fields = not is_cell and (
                section is not ReportSection.RECORDS
                or settings.format is not ReportFormat.EXCEL
                or settings.layout is not RecordLayout.SUMMARY
            )
            pair = _pair(result, pair_id, settings, self._working, fields=include_fields)
            if not is_cell:
                return pair
            index = _number(row, "mapping")
            mapping, rules = result.plan.rules[index]
            pair_row = result.paired.pairs.row(pair_id, named=True)
            source = operand(result, Side.SOURCE, mapping.source, pair_row["source_position"])
            target = operand(result, Side.TARGET, mapping.target, pair_row["target_position"])
            outcome = CELL_OUTCOMES[_number(row, "code")]
            difference, relative, unit = _differences(source, target)
            return ReportCell(
                FieldValue.of(source, settings.values),
                FieldValue.of(target, settings.values),
                outcome,
                rules,
                result.paired.rule_facts(pair_id, index),
                difference,
                relative,
                unit,
                pair,
                cell_location_at(result, Side.SOURCE, pair_row["source_position"], mapping.source),
                cell_location_at(result, Side.TARGET, pair_row["target_position"], mapping.target),
            )
        if section is ReportSection.ERRORS:
            side = _SIDES[_number(row, "side")]
            position = _number(row, "original_position")
            descriptor = next(
                column
                for column in _dataset(result, side).columns
                if column.position == _number(row, "column")
            )
            binding = ColumnBinding(
                _dataset(result, side).identity.version,
                descriptor.internal_id,
                descriptor.label,
                descriptor.position,
            )
            value = operand(result, side, binding, position)
            conversion = value.normalization.conversion if value.normalization else None
            record = original(row, fields=False)
            disposition = (
                "RETAINED_ERROR_PAIR"
                if record.pair_id is not None and record.outcome is RecordOutcome.ERROR
                else record.disposition
            )
            roles = value.normalization.roles if value.normalization else ()
            return ReportDiagnostic(
                FieldValue.of(value, settings.values),
                record,
                conversion.target if conversion else None,
                cell_location_at(result, side, position, binding),
                tuple(
                    role
                    for role in roles
                    if is_primary_error(
                        role, value.state, self.preview.metadata.comparison_mode, disposition
                    )
                ),
            )
        return original(row, audit=section is ReportSection.DEDUPLICATION)


def _number(row: dict[str, object], field: str) -> int:
    item = row[field]
    assert isinstance(item, int)
    return item


def _optional_number(row: dict[str, object], field: str) -> int | None:
    value = row.get(field)
    assert value is None or isinstance(value, int)
    return value


def _dataset(result: ReconciliationResult, side: Side) -> Dataset[object]:
    return (result.plan.source.original, result.plan.target.original)[side_index(side)]


def _bindings(result: ReconciliationResult, side: Side) -> tuple[ColumnBinding, ...]:
    dataset = _dataset(result, side)
    return tuple(
        ColumnBinding(dataset.identity.version, col.internal_id, col.label, col.position)
        for col in dataset.columns
    )


def _original(
    result: ReconciliationResult,
    row: dict[str, object],
    settings: ExportSettings,
    working: tuple[pl.Series, ...],
    *,
    fields: bool = True,
    audit: bool = False,
) -> ReportOriginal:
    side, pos = _SIDES[_number(row, "side")], _number(row, "original_position")
    if "outcome" not in row:
        row = ledger(result, side).row(pos, named=True)
    outcome = RecordOutcome(str(row["outcome"]))
    value = partial(operand, result, side, position=pos)
    keys = tuple(
        mapping.source if side is Side.SOURCE else mapping.target for mapping in result.plan.keys
    )
    selected = (
        tuple(
            binding
            for binding in _bindings(result, side)
            if settings.columns is None or binding in settings.columns
        )
        if fields
        else ()
    )
    return ReportOriginal(
        tuple(FieldValue.of(value(binding), settings.values) for binding in selected),
        tuple(FieldValue.of(value(binding), Values.BOTH) for binding in keys),
        outcome,
        reference_at(result, side, pos),
        working[side_index(side)][pos] if working else None,
        str(row["disposition"]),
        _optional_number(row, "pair_id"),
        _optional_number(row, "group_id"),
        _decision(result, side, pos) if audit else None,
        _key_issues(result, side, pos) if outcome is RecordOutcome.INVALID_KEY else (),
    )


def _pair(
    result: ReconciliationResult,
    pair_id: int,
    settings: ExportSettings,
    working: tuple[pl.Series, ...],
    *,
    fields: bool,
) -> ReportPair:
    assert result.paired is not None
    row = result.paired.pairs.row(pair_id, named=True)
    codes = result.paired.cell_codes.row(pair_id)[1:]
    source = _original(
        result,
        {"side": 0, "original_position": row["source_position"]},
        settings,
        working,
        fields=fields,
    )
    target = _original(
        result,
        {"side": 1, "original_position": row["target_position"]},
        settings,
        working,
        fields=fields,
    )
    return ReportPair(
        source,
        target,
        RecordOutcome(row["outcome"]),
        pair_id,
        row["basis"],
        tuple(
            mapping
            for (mapping, _), code in zip(result.plan.rules, codes, strict=True)
            if CELL_OUTCOMES[code] in (Outcome.VALUE_MISMATCH, Outcome.NULL_MISMATCH)
        ),
        codes.count(CELL_OUTCOMES.index(Outcome.ERROR)),
    )


def _differences(
    left: ComparisonOperand, right: ComparisonOperand
) -> tuple[Fraction | None, Fraction | None, str | None]:
    source, target = left.normalized, right.normalized
    if not (
        source is not None
        and target is not None
        and source.domain is target.domain
        and isinstance(source.value, Fraction)
        and isinstance(target.value, Fraction)
    ):
        return None, None, None
    delta = target.value - source.value
    if source.domain is Domain.NUMBER:
        return delta, 100 * delta / abs(source.value) if source.value else None, "numeric"
    if source.domain in (Domain.LOCAL, Domain.INSTANT, Domain.DATE):
        return delta, None, "days" if source.domain is Domain.DATE else "microseconds"
    return None, None, None


def section_query(section: ReportSection, mode: ComparisonMode) -> SectionQuery:
    """Return the unfiltered query for an applicable detail section."""
    if section in (ReportSection.GROUPS, ReportSection.SURPLUS_GROUPS) or (
        section is ReportSection.RULE_MATCHES and mode is ComparisonMode.KEYLESS
    ):
        view = {
            ReportSection.RULE_MATCHES: OccurrenceView.RULES,
            ReportSection.SURPLUS_GROUPS: OccurrenceView.SURPLUS,
        }.get(section, OccurrenceView.ALL)
        return OccurrenceQuery(view)
    if section is ReportSection.ERROR_PAIR_CELLS:
        return PairQuery(PairView.CELLS, outcome=RecordOutcome.ERROR)
    if section is ReportSection.EVALUATED_CELLS:
        return PairQuery(PairView.CELLS)
    if section in (
        ReportSection.RECORDS,
        ReportSection.MISMATCHES,
        ReportSection.CELLS,
        ReportSection.RULE_MATCHES,
    ):
        if section is ReportSection.CELLS:
            return PairQuery(PairView.MISMATCHES)
        if section is ReportSection.RULE_MATCHES:
            return PairQuery(PairView.RULES)
        return PairQuery(
            PairView.RECORDS,
            outcome=RecordOutcome.MISMATCH if section is ReportSection.MISMATCHES else None,
        )
    if section is ReportSection.DUPLICATES:
        return DuplicateQuery()
    if section is ReportSection.ERRORS:
        return DiagnosticQuery()
    if section in (ReportSection.SOURCE_ONLY, ReportSection.TARGET_ONLY):
        return OriginalQuery(
            OriginalView.UNMATCHED,
            Side.SOURCE if section is ReportSection.SOURCE_ONLY else Side.TARGET,
        )
    return OriginalQuery(
        {
            ReportSection.INVALID_KEYS: OriginalView.INVALID_KEYS,
            ReportSection.DEDUPLICATION: OriginalView.DEDUPLICATION,
            ReportSection.TRACEABILITY: OriginalView.TRACEABILITY,
        }[section]
    )


def _query(default: SectionQuery, chosen: SectionQuery | None) -> SectionQuery:
    if chosen is None:
        return default
    if type(chosen) is not type(default):
        raise ValueError("The selected filter does not apply to that report section.")
    if isinstance(chosen, (PairQuery, OriginalQuery, OccurrenceQuery)) and (
        not isinstance(default, (PairQuery, OriginalQuery, OccurrenceQuery))
        or (
            chosen.view is not default.view
            and not (
                isinstance(default, OccurrenceQuery)
                and isinstance(chosen, OccurrenceQuery)
                and default.view is OccurrenceView.ALL
                and chosen.view is OccurrenceView.EXACT
            )
        )
    ):
        raise ValueError("Use a filter for the selected report section.")
    if (
        isinstance(default, (PairQuery, OriginalQuery))
        and default.outcome is not None
        and (
            not isinstance(chosen, (PairQuery, OriginalQuery))
            or chosen.outcome not in (None, default.outcome)
        )
    ):
        raise ValueError("The selected outcome does not apply to that report section.")
    if (
        isinstance(default, OriginalQuery)
        and default.side is not None
        and (not isinstance(chosen, OriginalQuery) or chosen.side not in (None, default.side))
    ):
        raise ValueError("The selected side does not apply to that report section.")
    if len(chosen.search) > 256:
        raise ValueError("Use a search term no longer than 256 characters.")
    return chosen


def _relations(
    result: ReconciliationResult, query: SectionQuery, default: SectionQuery, discrepancies: bool
) -> Iterable[pl.DataFrame]:
    if isinstance(query, PairQuery):
        indices = mapping_indices(result, query.mappings)
        ids = pair_projection_ids(result, query)["reference"]
        if isinstance(default, PairQuery) and default.outcome is not None:
            assert result.paired is not None
            ids = ids.filter(result.paired.pairs["outcome"].gather(ids) == default.outcome)
        if query.view is PairView.RECORDS:
            yield pl.DataFrame({"pair_id": record_projection_ids(result, query, indices, ids)})
        else:
            yield from cell_projection_refs(result, query, indices, ids)
    elif isinstance(query, OriginalQuery):
        rows = original_relation(result, query)
        if isinstance(default, OriginalQuery) and default.side is not None:
            rows = rows.filter(pl.col("side") == side_index(default.side))
        yield rows
    elif isinstance(query, DuplicateQuery):
        rows = duplicate_relation(result, query.search.lower().strip(), include_key_columns=True)
        if discrepancies:
            rows = rows.filter(
                pl.col("status").is_in((DuplicateStatus.EXCLUDED, DuplicateStatus.UNRESOLVED))
            )
        yield rows if query.status is None else rows.filter(pl.col("status") == query.status)
    elif isinstance(query, DiagnosticQuery):
        if query.column is not None and not any(
            query.column in _bindings(result, side)
            for side in _SIDES
            if query.side is None or query.side is side
        ):
            raise ValueError("Select a diagnostic column from this result and side.")
        for side in _SIDES:
            if query.side is None or query.side is side:
                yield from (
                    rows.rename({"position": "original_position"}).with_columns(
                        pl.lit(side_index(side)).alias("side")
                    )
                    for rows, _ in diagnostic_relations(
                        result, side, query, query.search.lower().strip()
                    )
                )
    else:
        yield occurrence_relation(result, query)


def _contributors(
    result: ReconciliationResult,
    groups: pl.DataFrame,
    query: SectionQuery,
) -> pl.DataFrame:
    if groups.is_empty() or not isinstance(query, (DuplicateQuery, OccurrenceQuery)):
        return pl.DataFrame()
    members = []
    for side in _SIDES:
        records = ledger(result, side)
        if isinstance(query, DuplicateQuery):
            keys = [f"key_{i}" for i in range(len(result.plan.keys))]
            records = (
                records.join(_keys(result, side), on="record_id")
                .join(groups.select("report_group", *keys), on=keys)
                .drop(keys)
            )
        else:
            if query.side is not None and side is not query.side:
                continue
            records = records.join(groups.select("group_id", "report_group"), on="group_id")
            if query.view is OccurrenceView.SURPLUS:
                records = records.filter(
                    pl.col("outcome").is_in((RecordOutcome.SOURCE_ONLY, RecordOutcome.TARGET_ONLY))
                )
        members.append(records.with_columns(pl.lit(side_index(side)).alias("side")))
    return pl.concat(members, how="diagonal_relaxed").sort(
        "report_group", "side", "original_position"
    )


def _member_total(frame: pl.DataFrame, query: SectionQuery) -> int:
    if isinstance(query, DuplicateQuery):
        return int(frame["source_occurrences"].sum()) + int(frame["target_occurrences"].sum())
    if isinstance(query, OccurrenceQuery):
        suffix = "surplus" if query.view is OccurrenceView.SURPLUS else "occurrences"
        return sum(
            int(frame[f"{side.value.lower()}_{suffix}"].sum())
            for side in _SIDES
            if query.side is None or side is query.side
        )
    return 0


def _prefix(
    relations: Iterable[pl.DataFrame], limit: int | None, max_ids: int, query: SectionQuery
) -> tuple[pl.DataFrame, int, int]:
    total = kept = contributor_count = 0
    selected = []
    for frame in relations:
        total += frame.height
        contributor_count += _member_total(frame, query)
        take = frame.height if limit is None else min(frame.height, limit - kept)
        kept += take
        if kept > max_ids:
            raise ProjectionLimitError(
                "The selected report exceeds the detail budget. Choose a bounded scope."
            )
        if take:
            selected.append(frame.head(take))
    return (pl.concat(selected) if selected else pl.DataFrame()), total, contributor_count


def _config(result: ReconciliationResult) -> AppliedConfiguration:
    plan = result.plan
    parsing: list[EffectiveDelimitedSettings | ExcelParsingSnapshot] = []
    for input_version in (plan.source, plan.target):
        value = input_version.original.effective_settings
        if isinstance(value, EffectiveDelimitedSettings):
            parsing.append(value)
        elif isinstance(value, EffectiveExcelSettings):
            # Applied options and epoch identify the input interpretation. Formula caches
            # and expressions are dataset evidence, not portable configuration fields.
            parsing.append(ExcelParsingSnapshot(value.requested, input_version.epoch))
        else:
            raise ValueError("The pinned parsing configuration cannot be exported.")
    return AppliedConfiguration(
        plan.assessment.basis.settings,
        tuple(parsing),
        plan.mapping,
        plan.keys,
        (plan.source.normalization, plan.target.normalization),
        plan.rules,
    )


def resolve_report(
    result: ReconciliationResult,
    intent: ExportIntent,
    *,
    current: bool,
    previous_success: bool,
    max_ids: int,
    max_projection_bytes: int,
) -> ResolvedReport:
    if result.plan.attempt_id != intent.execution_id:
        raise ValueError("The requested result is unavailable.")
    settings = intent.settings
    effective = result.plan.assessment.basis.settings
    mode = effective.mode
    applicable = applicable_sections(
        mode,
        deduplication=effective.duplicates.source.enabled or effective.duplicates.target.enabled,
    )
    kind = settings.validate(applicable)
    if settings.columns is not None and not set(settings.columns) <= {
        binding for side in _SIDES for binding in _bindings(result, side)
    }:
        raise ValueError("Select optional columns from the pinned execution.")
    originals = tuple(_dataset(result, side) for side in _SIDES)
    data = tuple(
        ReportDataset(
            dataset.identity.version,
            dataset.identity.side,
            dataset.identity.source_format,
            dataset.identity.original_filename,
            dataset.identity.worksheet,
            dataset.identity.sha256,
            dataset.row_count,
            dataset.column_count,
        )
        for dataset in originals
    )
    warnings = (() if current else ("The selected result is stale.",)) + (
        ("The latest reconciliation attempt failed. Reporting the previous successful result.",)
        if previous_success
        else ()
    )
    meta = ReportMetadata(
        result.plan.attempt_id,
        result.application_version,
        result.started_at,
        result.duration_seconds,
        result.status,
        data,
        mode,
        effective.schema.policy.value,
        effective.acceptance.mode.value,
        result.summary.acceptance.verdict.value,
        warnings,
        settings,
        kind,
    )
    filters = dict(settings.filters)
    limit = settings.limit()
    parts: list[_Section] = []
    used = 0
    # A conservative bound includes input widths, prepared buffers and relation scratch.
    width_bound = 256 + 96 * sum(dataset.column_count for dataset in originals)
    input_bytes = sum(int(dataset.values.estimated_size()) for dataset in originals) + sum(
        int(column.cells.estimated_size())
        for prepared in result.preparation.prepared
        for column in prepared.columns
    )
    if input_bytes * 4 > max_projection_bytes:
        raise ProjectionLimitError("The pinned evidence exceeds the export planning budget.")
    for section in ReportSection:
        if section not in settings.sections:
            continue
        if section not in DETAIL:
            aggregate = {
                ReportSection.SUMMARY: result.summary.records,
                ReportSection.DATASETS: data,
                ReportSection.SCHEMA: result.summary.schema,
                ReportSection.COLUMNS: result.summary.columns
                if result.summary.columns is not None
                else Metric.inapplicable("Keyless comparison has no cell statistics."),
                ReportSection.ACCEPTANCE: result.summary.acceptance,
                ReportSection.QUALITY: (
                    result.summary.source_quality,
                    result.summary.target_quality,
                ),
                ReportSection.EXECUTION: meta,
            }.get(section)
            if section is ReportSection.CONFIGURATION:
                aggregate = _config(result)
            parts.append(
                _Section(
                    SectionPreview(section, Coverage(1, 1, 1, None, detail=False)),
                    aggregate=aggregate,
                )
            )
            continue
        default = section_query(section, mode)
        query = _query(default, filters.get(section))
        discrep = (
            settings.report_type is ReportType.DISCREPANCY and section is ReportSection.DUPLICATES
        )
        rows, filtered, filtered_members = _prefix(
            _relations(result, query, default, discrep), limit, max_ids - used, query
        )
        if default == query:
            available, available_members = filtered, filtered_members
        else:
            _, available, available_members = _prefix(
                _relations(result, default, default, discrep), 0, max_ids, default
            )
        used += rows.height
        members = pl.DataFrame()
        nested = None
        group_counts: tuple[tuple[int, int, int, int], ...] = ()
        if isinstance(query, (DuplicateQuery, OccurrenceQuery)):
            if rows.is_empty():
                rows = rows.with_row_index("report_group")
            elif isinstance(query, OccurrenceQuery):
                rows = rows.with_columns(pl.col("group_id").alias("report_group"))
            else:
                rows = rows.with_columns(
                    pl.coalesce(pl.col("source_ref") * 2, pl.col("target_ref") * 2 + 1).alias(
                        "report_group"
                    )
                )
            members = _contributors(result, rows, query)
            total_members = members.height
            all_counts = (
                dict(members.group_by("report_group").len().iter_rows()) if total_members else {}
            )
            if limit is not None:
                members = members.head(limit)
            if total_members:
                selected_counts = dict(members.group_by("report_group").len().iter_rows())
                group_counts = tuple(
                    (group, count, count, selected_counts.get(group, 0))
                    for group, count in sorted(all_counts.items())
                )
            nested = Coverage(available_members, filtered_members, members.height, limit)
            used += members.height
        if used > max_ids or used * width_bound + input_bytes * 4 > max_projection_bytes:
            raise ProjectionLimitError(
                "The selected fields and contributors exceed the export work budget."
            )
        parts.append(
            _Section(
                SectionPreview(
                    section,
                    Coverage(available, filtered, rows.height, limit),
                    nested,
                    group_counts,
                    query,
                ),
                rows,
                members,
            )
        )
    working: tuple[pl.Series, ...] = ()
    if mode is ComparisonMode.ROW_POSITION:
        working = tuple(
            ledger(result, side)
            .select(pl.when("eligible").then(pl.col("eligible").cum_sum()).otherwise(None))
            .to_series()
            for side in _SIDES
        )
    return ResolvedReport(
        ReportPreview(
            meta,
            tuple(part.preview for part in parts),
            used * width_bound + input_bytes * 4,
            tuple(
                tuple(
                    col
                    for col in _bindings(result, side)
                    if settings.columns is None or col in settings.columns
                )
                for side in _SIDES
            ),
            tuple(mapping for mapping, _ in result.plan.rules),
            result.plan.keys,
        ),
        result,
        tuple(parts),
        working,
    )
