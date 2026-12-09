"""Project typed R09 evidence into R08 operands and pre-removal collision diagnostics."""

from decimal import Decimal
from fractions import Fraction

import polars as pl

from diffiq.domain.deduplication import (
    Operand,
    WorkingOperands,
    original_operand,
    original_order,
    rank_order_operand,
)
from diffiq.domain.duplicates import DeduplicationConfig
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.normalization import TemporalRules
from diffiq.domain.normalization_prepare import CellState, PreparedDataset


def _key_operand[Options](prepared: PreparedDataset[Options], name: str, epoch: str) -> Operand:
    original = original_operand(prepared.dataset.values[name], epoch)
    normalized = prepared.column(name)
    if normalized is None:
        return original
    cells = normalized.cells
    return Operand(
        cells.select(
            pl.when(pl.col("state") == CellState.ORIGINAL)
            .then(pl.coalesce(pl.col("key"), original.value))
            .otherwise("key")
        ).to_series(),
        cells.select(
            pl.when(pl.col("state").is_in([CellState.EXCEL_ERROR, CellState.FAILED])).then("state")
        ).to_series(),
    )


def _temporal_order(value: str) -> tuple[str, str | Decimal | Fraction]:
    # Canonical ISO date/local/UTC keys sort in chronological order within their domain.
    domain, _, exact = value.partition(":")
    return domain, exact


def deduplication_operands[Options](
    prepared: PreparedDataset[Options], config: DeduplicationConfig, epoch: str
) -> WorkingOperands:
    keys = {
        item.internal_id: _key_operand(prepared, item.internal_id, epoch) for item in config.key
    }
    order = {}
    for item in config.order:
        name = item.column.internal_id
        column = prepared.column(name)
        if column is None:
            order[name] = original_order(prepared.dataset.values[name], epoch)
        else:
            operand = _key_operand(prepared, name, epoch)
            if isinstance(column.rule.conversion, TemporalRules):
                order[name] = rank_order_operand(operand, order_key=_temporal_order)
            else:
                order[name] = rank_order_operand(operand)
    return WorkingOperands(prepared.version, prepared.record_ids, keys, order)


def count_key_collisions[Options](
    prepared: PreparedDataset[Options],
    columns: tuple[ColumnBinding, ...],
    epoch: str,
) -> int:
    """Count prepared groups that combine distinct valid original tuples before deduplication."""
    if not columns or all(prepared.column(column.internal_id) is None for column in columns):
        return 0
    original_names = [f"original_{idx}" for idx in range(len(columns))]
    working_names = [f"prepared_{idx}" for idx in range(len(columns))]
    names = tuple(column.internal_id for column in columns)
    originals = [
        original_operand(prepared.dataset.values[column_id], epoch).value.rename(name)
        for column_id, name in zip(names, original_names, strict=True)
    ]
    working = [
        _key_operand(prepared, column_id, epoch).value.rename(name)
        for column_id, name in zip(names, working_names, strict=True)
    ]
    return (
        pl.DataFrame(originals + working)
        .drop_nulls()
        .group_by(working_names)
        .agg(pl.struct(original_names).n_unique().alias("original_tuples"))
        .filter(pl.col("original_tuples") > 1)
        .height
    )
