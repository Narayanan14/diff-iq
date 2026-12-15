"""Bounded R13 projections over the stored comparison and original-record evidence."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from uuid import UUID

import polars as pl

from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.comparison_operands import ComparisonOperand, operand_at
from diffiq.domain.dataset import ValueKind
from diffiq.domain.mapping import ColumnBinding, ColumnPair
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.normalization_prepare import CellState
from diffiq.domain.paired_matching import CELL_OUTCOMES
from diffiq.domain.reconciliation import ReconciliationResult
from diffiq.domain.sources import Side
from diffiq.services.investigation_evidence import (
    MISMATCH_CODES,
    RecordRef,
    bounded,
    check_page,
    reference_at,
    side_index,
    working_position,
)
from diffiq.services.investigation_queries import (
    Category,
    InvestigationQuery,
    ResultScope,
    SortBy,
    scoped_relation,
)


class PairView(StrEnum):
    RECORDS = "Paired records"
    MISMATCHES = "Mismatched cells"
    RULES = "Rule-based cells"
    CELLS = "Evaluated cells"


@dataclass(frozen=True, slots=True)
class PairQuery:
    view: PairView
    mappings: tuple[ColumnPair, ...] = ()
    search: str = ""
    outcome: RecordOutcome | None = None
    cell_outcome: Outcome | None = None
    source_record: int | None = None
    target_record: int | None = None
    min_mismatches: int | None = None
    max_mismatches: int | None = None
    min_difference: Fraction | None = None
    max_difference: Fraction | None = None
    sort: SortBy = SortBy.REFERENCE
    descending: bool = False


@dataclass(frozen=True, slots=True)
class ProjectionScope[Query]:
    execution_id: UUID
    query: Query


@dataclass(frozen=True, slots=True)
class ProjectionPage[Query, Row]:
    scope: ProjectionScope[Query]
    items: tuple[Row, ...]
    total: int
    offset: int

    @property
    def page_range(self) -> tuple[int, int] | None:
        if not self.items:
            return None
        return self.offset + 1, self.offset + len(self.items)


@dataclass(frozen=True, slots=True)
class ValuePreview:
    text: str | None
    characters: int

    @property
    def has_more(self) -> bool:
        return self.text is not None and self.characters > len(self.text)


@dataclass(frozen=True, slots=True)
class OperandPreview:
    original: ValuePreview
    prepared: ValuePreview
    original_kind: ValueKind | None
    state: CellState


@dataclass(frozen=True, slots=True)
class KeyComponent:
    mapping: ColumnPair
    source: OperandPreview | None
    target: OperandPreview | None


@dataclass(frozen=True, slots=True)
class PairContext:
    source: RecordRef
    target: RecordRef
    keys: tuple[KeyComponent, ...]
    comparison_position: int | None


@dataclass(frozen=True, slots=True)
class CellRow:
    pair_id: int
    mapping: ColumnPair
    pair: PairContext
    source: OperandPreview
    target: OperandPreview
    outcome: Outcome


@dataclass(frozen=True, slots=True)
class PairRow:
    pair_id: int
    pair: PairContext
    outcome: RecordOutcome
    basis: str
    mismatched_mappings: tuple[ColumnPair, ...]
    compared: int
    matched: int
    error_cells: int

    @property
    def mismatches(self) -> int:
        return len(self.mismatched_mappings)


# Keep list rows narrow. The original/prepared value windows and cell detail are independent reads.
_PREVIEW_CHARS = 96
# Each chunk is scanned in established pair order. Cap even a dense all-mappings scratch relation.
_CELL_CHUNK = 16_384
_ERROR_CODE = CELL_OUTCOMES.index(Outcome.ERROR)
_NULL_CODE = CELL_OUTCOMES.index(Outcome.NULL)
_RULE_CODES = tuple(
    CELL_OUTCOMES.index(outcome)
    for outcome in (Outcome.NORMALIZED, Outcome.ROUNDED, Outcome.TOLERANCE)
)


def check_scope[Query](
    result: ReconciliationResult, scope: ProjectionScope[Query], offset: int, limit: int
) -> None:
    check_page(offset, limit)
    if scope.execution_id != result.plan.attempt_id:
        raise ValueError("This scope belongs to a different execution.")


def operand(
    result: ReconciliationResult, side: Side, binding: ColumnBinding, position: int
) -> ComparisonOperand:
    index = side_index(side)
    item = (result.plan.source, result.plan.target)[index]
    return operand_at(result.preparation.prepared[index], binding, position, epoch=item.epoch)


def preview(operand: ComparisonOperand) -> OperandPreview:
    original = operand.original
    raw = str(original.value) if original is not None else None
    prepared = operand.prepared_value
    return OperandPreview(
        ValuePreview(raw[:_PREVIEW_CHARS] if raw is not None else None, len(raw or "")),
        ValuePreview(
            prepared[:_PREVIEW_CHARS] if prepared is not None else None, len(prepared or "")
        ),
        original.kind if original is not None else None,
        operand.state,
    )


def key_components(
    result: ReconciliationResult, source: int | None, target: int | None
) -> tuple[KeyComponent, ...]:
    return tuple(
        KeyComponent(
            mapping,
            None
            if source is None
            else preview(operand(result, Side.SOURCE, mapping.source, source)),
            None
            if target is None
            else preview(operand(result, Side.TARGET, mapping.target, target)),
        )
        for mapping in result.plan.keys
    )


def mapping_indices(
    result: ReconciliationResult, mappings: tuple[ColumnPair, ...]
) -> tuple[int, ...]:
    names = {mapping: index for index, (mapping, _) in enumerate(result.plan.rules)}
    if len(set(mappings)) != len(mappings) or any(mapping not in names for mapping in mappings):
        raise ValueError("Select distinct ordinary comparison mappings from this execution.")
    return (
        tuple(sorted(names[mapping] for mapping in mappings)) if mappings else tuple(names.values())
    )


def pair_projection_ids(result: ReconciliationResult, query: PairQuery) -> pl.DataFrame:
    numeric = (
        query.sort is SortBy.MAGNITUDE
        or query.min_difference is not None
        or query.max_difference is not None
    )
    if numeric and len(query.mappings) != 1:
        raise ValueError(
            "Select one comparison mapping for numeric difference filtering or sorting."
        )
    base = InvestigationQuery(
        Category.COLUMN if numeric else Category.PAIRED,
        search=query.search,
        record_outcome=query.outcome,
        column=query.mappings[0] if numeric else None,
        min_mismatches=query.min_mismatches,
        max_mismatches=query.max_mismatches,
        min_difference=query.min_difference,
        max_difference=query.max_difference,
        sort=query.sort,
        descending=query.descending,
        source_record=query.source_record,
        target_record=query.target_record,
    )
    rows = scoped_relation(result, ResultScope(result.plan.attempt_id, base))
    if query.sort is SortBy.REFERENCE and query.descending:
        rows = rows.reverse()
    return rows.select("reference")


def _pair_context(result: ReconciliationResult, source: int, target: int) -> PairContext:
    return PairContext(
        reference_at(result, Side.SOURCE, source),
        reference_at(result, Side.TARGET, target),
        key_components(result, source, target),
        working_position(result, Side.SOURCE, source),
    )


def record_projection_ids(
    result: ReconciliationResult,
    query: PairQuery,
    indices: tuple[int, ...],
    ids: pl.Series,
) -> pl.Series:
    assert result.paired is not None
    codes = result.paired.cell_codes
    if query.mappings or query.cell_outcome is not None:
        selected = [f"column_{index}" for index in indices]
        wanted = (
            MISMATCH_CODES
            if query.cell_outcome is None
            else (CELL_OUTCOMES.index(query.cell_outcome),)
        )
        if not selected:
            return ids.head(0)
        ids = ids.filter(
            codes.select(selected)[ids]
            .select(pl.any_horizontal(pl.col(name).is_in(wanted) for name in selected))
            .to_series()
        )

    return ids


def _record_rows(
    result: ReconciliationResult,
    query: PairQuery,
    indices: tuple[int, ...],
    ids: pl.Series,
    offset: int,
    limit: int,
) -> tuple[Iterable[PairRow], int]:
    assert result.paired is not None
    codes = result.paired.cell_codes
    pairs = result.paired.pairs
    ids = record_projection_ids(result, query, indices, ids)

    def hydrate() -> Iterator[PairRow]:
        for pair_id in ids.slice(offset, limit):
            pair = pairs.row(pair_id, named=True)
            row = codes.row(pair_id)[1:]
            yield PairRow(
                pair_id,
                _pair_context(result, pair["source_position"], pair["target_position"]),
                RecordOutcome(pair["outcome"]),
                pair["basis"],
                tuple(
                    result.plan.rules[index][0]
                    for index, code in enumerate(row)
                    if code in MISMATCH_CODES
                ),
                len(row),
                len(row) - sum(code in (*MISMATCH_CODES, _ERROR_CODE) for code in row),
                row.count(_ERROR_CODE),
            )

    return hydrate(), len(ids)


def _rule_mask(
    result: ReconciliationResult, index: int, codes: pl.Series, pairs: pl.DataFrame
) -> pl.Series:
    mask = codes.is_in(_RULE_CODES)
    nulls = codes == _NULL_CODE
    if not nulls.any():
        return mask
    mapping = result.plan.rules[index][0]
    for side, binding in ((Side.SOURCE, mapping.source), (Side.TARGET, mapping.target)):
        prepared = result.preparation.prepared[side_index(side)].column(binding.internal_id)
        assert prepared is not None
        states = prepared.cells["state"].gather(pairs[f"{side.value.lower()}_position"])
        mask |= nulls & (states == CellState.NORMALIZED_NULL)
    return mask


def cell_projection_refs(
    result: ReconciliationResult, query: PairQuery, indices: tuple[int, ...], ids: pl.Series
) -> Iterator[pl.DataFrame]:
    assert result.paired is not None
    codes = result.paired.cell_codes
    pairs = result.paired.pairs.select("source_position", "target_position")
    length = max(1, _CELL_CHUNK // max(1, len(indices)))
    if not indices:
        return
    for offset in range(0, len(ids), length):
        chunk = ids.slice(offset, length)
        pair_positions = pairs[chunk]
        frames = []
        for index in indices:
            outcomes = codes[f"column_{index}"].gather(chunk)
            if query.view is PairView.CELLS:
                mask = outcomes.is_not_null()
            elif query.view is PairView.MISMATCHES:
                mask = outcomes.is_in(MISMATCH_CODES)
            else:
                mask = _rule_mask(result, index, outcomes, pair_positions)
            if query.cell_outcome is not None:
                mask &= outcomes == CELL_OUTCOMES.index(query.cell_outcome)
            if mask.any():
                frames.append(
                    pl.DataFrame({"pair_id": chunk, "code": outcomes})
                    .with_row_index("position")
                    .filter(mask)
                    .with_columns(pl.lit(index, dtype=pl.UInt32).alias("mapping"))
                )
        if frames:
            yield pl.concat(frames).sort("position", "mapping").drop("position")


def _selected_rows(
    segments: Iterable[pl.DataFrame], offset: int, limit: int
) -> tuple[list[tuple[int, ...]], int]:
    total = 0
    page: list[tuple[int, ...]] = []
    for rows in segments:
        start = max(0, offset - total)
        count = min(rows.height - start, limit - len(page))
        if count > 0:
            page.extend(rows.slice(start, count).iter_rows())
        total += rows.height
    return page, total


def pair_projection(
    result: ReconciliationResult, scope: ProjectionScope[PairQuery], offset: int, limit: int
) -> ProjectionPage[PairQuery, PairRow | CellRow]:
    check_scope(result, scope, offset, limit)
    if result.paired is None:
        raise ValueError("Paired records and cells are unavailable in keyless mode.")
    query = scope.query
    indices = mapping_indices(result, query.mappings)
    ids = pair_projection_ids(result, query)["reference"]
    if query.view is PairView.RECORDS:
        items, total = _record_rows(result, query, indices, ids, offset, limit)
        return ProjectionPage(scope, bounded(items, total).items, total, offset)
    refs, total = _selected_rows(cell_projection_refs(result, query, indices, ids), offset, limit)
    pairs = result.paired.pairs.select("source_position", "target_position")

    def hydrate() -> Iterator[CellRow]:
        for pair_id, code, index in refs:
            source, target = pairs.row(pair_id)
            mapping = result.plan.rules[index][0]
            yield CellRow(
                pair_id,
                mapping,
                _pair_context(result, source, target),
                preview(operand(result, Side.SOURCE, mapping.source, source)),
                preview(operand(result, Side.TARGET, mapping.target, target)),
                CELL_OUTCOMES[code],
            )

    return ProjectionPage(scope, bounded(hydrate(), total).items, total, offset)
