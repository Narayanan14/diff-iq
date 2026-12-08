"""Read-only semantic type evidence independently of detailed profiling."""

from dataclasses import dataclass

import polars as pl

from diffiq.domain.dataset import Dataset, ValueKind

INTEGER_TEXT = r"^[+-]?(?:0|[1-9][0-9]*)$"
DECIMAL_TEXT = r"^[+-]?(?:(?:0|[1-9][0-9]*)(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,6})?$"


@dataclass(frozen=True, slots=True)
class TypeEvidence:
    kind: ValueKind | None
    mixed: bool = False


def infer_column(values: pl.Series) -> TypeEvidence:
    if values.dtype == pl.String:
        text = values.drop_nulls()
        if text.is_empty():
            return TypeEvidence(None)
        if text.str.contains(INTEGER_TEXT).all():
            return TypeEvidence(ValueKind.INTEGER)
        if text.str.contains(DECIMAL_TEXT).all():
            return TypeEvidence(ValueKind.DECIMAL)
        if text.str.to_lowercase().is_in(["true", "false"]).all():
            return TypeEvidence(ValueKind.BOOLEAN)
        return TypeEvidence(ValueKind.TEXT)

    kinds = {
        ValueKind(kind)
        for kind in values.struct.field("kind").drop_nulls().unique()
        if kind not in (ValueKind.NULL, ValueKind.EXCEL_ERROR)
    }
    if kinds <= {ValueKind.INTEGER, ValueKind.DECIMAL} and ValueKind.DECIMAL in kinds:
        return TypeEvidence(ValueKind.DECIMAL)
    if len(kinds) == 1:
        return TypeEvidence(kinds.pop())
    return TypeEvidence(None, mixed=bool(kinds))


def infer_schema[Options](dataset: Dataset[Options]) -> dict[str, TypeEvidence]:
    return {column.name: infer_column(column) for column in dataset.values}
