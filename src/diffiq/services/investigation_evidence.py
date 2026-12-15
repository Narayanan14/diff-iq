"""Read-only detail projections of a pinned reconciliation result."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

import polars as pl

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome, RuleResult
from diffiq.domain.comparison_operands import ComparisonOperand, operand_at
from diffiq.domain.dataset import ColumnDescriptor, RecordLocation, ValueKind
from diffiq.domain.duplicates import DuplicateBasis
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.normalization_prepare import CellState
from diffiq.domain.paired_matching import CELL_OUTCOMES
from diffiq.domain.reconciliation import ReconciliationResult
from diffiq.domain.result_quality import is_primary_error
from diffiq.domain.sources import Side, SourceFormat

MAX_ROWS = 100
MAX_BYTES = 256 * 1024
MISMATCH_CODES = tuple(
    CELL_OUTCOMES.index(value) for value in (Outcome.VALUE_MISMATCH, Outcome.NULL_MISMATCH)
)
RULE_MATCH_CODES = tuple(
    CELL_OUTCOMES.index(value) for value in (Outcome.NORMALIZED, Outcome.ROUNDED, Outcome.TOLERANCE)
)


class RecordFields(StrEnum):
    ORIGINAL = "Original record"
    KEYS = "Reconciliation key"
    ERRORS = "Conversion diagnostics"
    DEDUPLICATION = "Deduplication operands"


@dataclass(frozen=True, slots=True)
class RecordRef:
    execution_id: UUID
    dataset_version: UUID
    side: Side
    filename: str
    worksheet: str | None
    record_id: int
    ingested_row: int
    location: RecordLocation


@dataclass(frozen=True, slots=True)
class RecordDetail:
    reference: RecordRef
    outcome: RecordOutcome
    disposition: str
    eligible: bool
    pair_id: int | None
    group_id: int | None
    working_position: int | None
    audit_group: int | None
    audit_survivor: int | None
    audit_reason: str
    diagnostic_count: int


@dataclass(frozen=True, slots=True)
class FieldDetail:
    operand: ComparisonOperand
    location: RecordLocation
    primary_error: bool


@dataclass(frozen=True, slots=True)
class DetailPage[T]:
    items: tuple[T, ...]
    total: int


@dataclass(frozen=True, slots=True)
class PairDetail:
    source: RecordDetail
    target: RecordDetail
    outcome: RecordOutcome
    basis: str
    mismatches: int


@dataclass(frozen=True, slots=True)
class ValueWindow:
    text: str | None
    characters: int
    state: CellState


VALUE_WINDOW = 8_192


def check_page(offset: int, limit: int) -> None:
    if offset < 0 or not 1 <= limit <= MAX_ROWS:
        raise ValueError("Select a nonnegative offset and up to 100 rows.")


def bounded[T](items: Iterable[T], total: int) -> DetailPage[T]:
    # Charge encoded display evidence, including both sides, types and labels.
    page = []
    size = 0
    for item in items:
        size += len(repr(item).encode("utf-8"))
        if size > MAX_BYTES:
            raise ValueError(
                "This detail exceeds the display budget. Request fewer fields or rows."
            )
        page.append(item)
    return DetailPage(tuple(page), total)


def side_index(side: Side) -> int:
    return 0 if side is Side.SOURCE else 1


def ledger(result: ReconciliationResult, side: Side) -> pl.DataFrame:
    return result.source_records if side is Side.SOURCE else result.target_records


def error_masks(
    result: ReconciliationResult, side: Side, position: int | None = None
) -> Iterator[tuple[ColumnDescriptor, pl.Series]]:
    """Yield column identity and one boolean per original, or per selected position."""
    prepared = result.preparation.prepared[side_index(side)]
    active = {column.rule.column.internal_id: column for column in prepared.columns}
    dataset = prepared.dataset
    values = dataset.values
    for column in dataset.columns:
        if evidence := active.get(column.internal_id):
            values_at = evidence.cells["state"]
            if position is not None:
                values_at = values_at.slice(position, 1)
            yield column, values_at.is_in([CellState.FAILED, CellState.EXCEL_ERROR])
        elif dataset.identity.source_format is SourceFormat.EXCEL:
            raw = values[column.internal_id]
            if position is not None:
                raw = raw.slice(position, 1)
            yield column, raw.struct.field("kind").eq(ValueKind.EXCEL_ERROR).fill_null(False)


def _location(row: dict[str, int], column: int | None = None) -> RecordLocation:
    excel_row = row.get("worksheet_row")
    cell = None
    if column is not None and excel_row is not None:
        letters = ""
        while column:
            column, remainder = divmod(column - 1, 26)
            letters = chr(65 + remainder) + letters
        cell = f"{letters}{excel_row}"
    return RecordLocation(
        row.get("original_record"), row.get("line_start"), row.get("line_end"), excel_row, cell
    )


def _position(result: ReconciliationResult, side: Side, record_id: int) -> int:
    records = ledger(result, side)
    # IDs are original locations and need not be dense after ingestion.
    match = records.filter(pl.col("record_id") == record_id)["original_position"]
    if len(match) != 1:
        raise ValueError("Select an original record from this execution.")
    return int(match.item())


def cell_location_at(
    result: ReconciliationResult, side: Side, position: int, column: ColumnBinding
) -> RecordLocation:
    dataset = result.preparation.prepared[side_index(side)].dataset
    return _location(dataset.lineage.row(position, named=True), column.position)


def reference_at(result: ReconciliationResult, side: Side, position: int) -> RecordRef:
    dataset = result.preparation.prepared[side_index(side)].dataset
    original = dataset.lineage.row(position, named=True)
    identity = dataset.identity
    return RecordRef(
        result.plan.attempt_id,
        identity.version,
        side,
        identity.original_filename,
        identity.worksheet,
        original["record_id"],
        original["ingested_row"],
        _location(original),
    )


def working_position(result: ReconciliationResult, side: Side, position: int) -> int | None:
    if result.plan.assessment.basis.settings.mode is ComparisonMode.ROW_POSITION:
        eligible = ledger(result, side)["eligible"]
        if eligible[position]:
            return int(eligible.head(position + 1).sum())
    return None


def record_detail(result: ReconciliationResult, side: Side, record_id: int) -> RecordDetail:
    return _record_at(result, side, _position(result, side, record_id))


def original_value_window(
    result: ReconciliationResult,
    side: Side,
    record_id: int,
    column_id: str,
    *,
    prepared_value: bool,
    offset: int,
) -> ValueWindow:
    if offset < 0:
        raise ValueError("Select a nonnegative character offset.")
    index = side_index(side)
    prepared = result.preparation.prepared[index]
    column = next(
        (item for item in prepared.dataset.columns if item.internal_id == column_id), None
    )
    if column is None:
        raise ValueError("Select a column from this original dataset.")
    binding = ColumnBinding(prepared.version, column_id, column.label, column.position)
    item = (result.plan.source, result.plan.target)[index]
    operand = operand_at(prepared, binding, _position(result, side, record_id), epoch=item.epoch)
    value = (
        operand.prepared_value
        if prepared_value
        else (str(operand.original.value) if operand.original is not None else None)
    )
    return ValueWindow(
        value[offset : offset + VALUE_WINDOW] if value is not None else None,
        len(value) if value is not None else 0,
        operand.state,
    )


def _record_at(result: ReconciliationResult, side: Side, position: int) -> RecordDetail:
    index = side_index(side)
    records = ledger(result, side)
    row = records.row(position, named=True)
    audit = result.preparation.audits[index].page(position, 1).row(0, named=True)
    return RecordDetail(
        reference_at(result, side, position),
        RecordOutcome(row["outcome"]),
        row["disposition"],
        row["eligible"],
        row.get("pair_id"),
        row.get("group_id"),
        working_position(result, side, position),
        audit["group"],
        audit["retained_record_id"],
        audit["reason"],
        sum(int(mask.item()) for _, mask in error_masks(result, side, position)),
    )


def record_fields(
    result: ReconciliationResult,
    side: Side,
    record_id: int,
    fields: RecordFields,
    offset: int,
    limit: int,
    *,
    visible_columns: tuple[ColumnBinding, ...] | None = None,
) -> DetailPage[FieldDetail]:
    check_page(offset, limit)
    index = side_index(side)
    position = _position(result, side, record_id)
    prepared = result.preparation.prepared[index]
    item = (result.plan.source, result.plan.target)[index]
    original = prepared.dataset.lineage.row(position, named=True)
    columns = prepared.dataset.columns
    if fields is RecordFields.KEYS:
        key_names = [
            (pair.source if side is Side.SOURCE else pair.target).internal_id
            for pair in result.plan.keys
        ]
        descriptors = {column.internal_id: column for column in columns}
        columns = tuple(descriptors[name] for name in key_names)
    elif fields is RecordFields.ERRORS:
        columns = tuple(
            column for column, mask in error_masks(result, side, position) if mask.item()
        )
    elif fields is RecordFields.DEDUPLICATION:
        config = result.preparation.audits[index].config
        names = {column.internal_id for column in config.key}
        names.update(order.column.internal_id for order in config.order)
        if config.basis is not DuplicateBasis.EXACT:
            columns = tuple(column for column in columns if column.internal_id in names)
    if visible_columns is not None:
        available = {
            ColumnBinding(prepared.version, c.internal_id, c.label, c.position): c for c in columns
        }
        if len(set(visible_columns)) != len(visible_columns) or not all(
            column in available for column in visible_columns
        ):
            raise ValueError("Select distinct visible columns from this record view.")
        columns = tuple(available[column] for column in visible_columns)
    row = ledger(result, side).row(position, named=True)
    disposition = row["disposition"]
    if row.get("pair_id") is not None and row["outcome"] == RecordOutcome.ERROR:
        disposition = "RETAINED_ERROR_PAIR"
    mode = result.plan.assessment.basis.settings.mode

    def fields_in_page() -> Iterator[FieldDetail]:
        for column in columns[offset : offset + limit]:
            binding = ColumnBinding(
                prepared.version, column.internal_id, column.label, column.position
            )
            operand = operand_at(prepared, binding, position, epoch=item.epoch)
            roles = operand.normalization.roles if operand.normalization else ()
            primary = operand.failed and any(
                is_primary_error(role, operand.state, mode, disposition) for role in roles
            )
            yield FieldDetail(operand, _location(original, column.position), primary)

    return bounded(fields_in_page(), len(columns))


def diagnostic_field(
    result: ReconciliationResult, side: Side, record_id: int, column: ColumnBinding
) -> FieldDetail:
    page = record_fields(
        result, side, record_id, RecordFields.ERRORS, 0, 1, visible_columns=(column,)
    )
    return page.items[0]


def pair_detail(result: ReconciliationResult, pair_id: int) -> PairDetail:
    if result.paired is None or not 0 <= pair_id < result.paired.pairs.height:
        raise ValueError("Select an established pair from this execution.")
    pair = result.paired.pairs.row(pair_id, named=True)
    codes = result.paired.cell_codes.row(pair_id)[1:]
    return PairDetail(
        _record_at(result, Side.SOURCE, pair["source_position"]),
        _record_at(result, Side.TARGET, pair["target_position"]),
        RecordOutcome(pair["outcome"]),
        pair["basis"],
        sum(code in MISMATCH_CODES for code in codes),
    )


def pair_cells(
    result: ReconciliationResult,
    pair_id: int,
    offset: int,
    limit: int,
    *,
    mismatched_only: bool = False,
    outcomes: tuple[Outcome, ...] = (),
    rule_matches_only: bool = False,
) -> DetailPage[RuleResult]:
    check_page(offset, limit)
    if result.paired is None or not 0 <= pair_id < result.paired.pairs.height:
        raise ValueError("Select an established pair from this execution.")
    codes = result.paired.cell_codes.row(pair_id)[1:]
    positions = result.paired.pairs.select("source_position", "target_position").row(pair_id)
    columns = []
    for index, code in enumerate(codes):
        if mismatched_only and code not in MISMATCH_CODES:
            continue
        if outcomes and CELL_OUTCOMES[code] not in outcomes:
            continue
        if rule_matches_only and code not in RULE_MATCH_CODES:
            if CELL_OUTCOMES[code] is not Outcome.NULL:
                continue
            mapping = result.plan.rules[index][0]
            states = (
                prepared.column(binding.internal_id)
                for prepared, binding in zip(
                    result.preparation.prepared, (mapping.source, mapping.target), strict=True
                )
            )
            if not any(
                column is not None and column.cells["state"][position] == CellState.NORMALIZED_NULL
                for column, position in zip(states, positions, strict=True)
            ):
                continue
        columns.append(index)
    return bounded(
        (result.explain_cell(pair_id, index) for index in columns[offset : offset + limit]),
        len(columns),
    )
