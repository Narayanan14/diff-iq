"""Immutable columnar R09 preparation and diagnostics."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

import polars as pl
from pydantic import PositiveInt

from diffiq.domain.dataset import Dataset, ValueKind
from diffiq.domain.normalization import (
    BooleanRules,
    EffectiveRule,
    NullRules,
    NumericRules,
    SettingsModel,
    boolean_token,
    boolean_tokens,
    numeric_token,
    transform_text,
)
from diffiq.domain.normalization_values import ConversionIssue, numeric_value, temporal_value
from diffiq.domain.profiling import original_value


class CellState(StrEnum):
    ORIGINAL = "ORIGINAL"
    PREPARED = "PREPARED"
    ORIGINAL_NULL = "ORIGINAL_NULL"
    NORMALIZED_NULL = "NORMALIZED_NULL"
    EXCEL_ERROR = "EXCEL_CELL_ERROR"
    FAILED = "CONVERSION_ERROR"


class NormalizationLimit(ValueError):
    """An exact preparation exceeds admitted resources."""


class NormalizationLimits(SettingsModel):
    work_bytes: PositiveInt = 256 * 1024 * 1024
    component_cells: PositiveInt = 2_000_000


_CELLS = pl.Struct(
    {name: pl.String for name in ("kind", "value", "key", "state", "reason", "format")}
)
_TEXT = (ValueKind.TEXT, ValueKind.FORMULA_TEXT)
_NUMERIC = (ValueKind.INTEGER, ValueKind.DECIMAL)
_FAILURES = (CellState.EXCEL_ERROR, CellState.FAILED)


def _cell(
    state: CellState,
    *,
    kind: str | None = None,
    value: str | None = None,
    key: str | None = None,
    reason: str | None = None,
    grammar: str | None = None,
) -> dict[str, str | None]:
    return dict(kind=kind, value=value, key=key, state=state.value, reason=reason, format=grammar)


def _null_reason(text: str, rules: NullRules) -> str | None:
    if rules.empty and text == "":
        return "EMPTY_STRING"
    if rules.whitespace_only and text.isspace():
        return "WHITESPACE_ONLY"
    if not rules.transformed and text in rules.literals:
        return "NULL_TOKEN"
    return None


def _bool_value(
    kind: ValueKind,
    value: str | bool,
    config: BooleanRules,
    tokens: tuple[frozenset[str], frozenset[str]],
) -> bool:
    if isinstance(value, bool):
        return value
    if kind in _NUMERIC:
        try:
            number = numeric_token(value)
        except ValueError:
            raise ConversionIssue("NUMERIC_OUT_OF_RANGE") from None
        if number in config.true_numbers:
            return True
        if number in config.false_numbers:
            return False
    if kind in _TEXT:
        token = boolean_token(value, config)
        if token in tokens[0]:
            return True
        if token in tokens[1]:
            return False
    raise ConversionIssue("UNRECOGNIZED_BOOLEAN_VALUE")


def _value_kernel(rule: EffectiveRule, epoch: str) -> Callable[[object], dict[str, str | None]]:
    nulls = rule.string.nulls
    transformed_literals = (
        frozenset(transform_text(item, rule.string) for item in nulls.literals)
        if nulls and nulls.transformed
        else frozenset()
    )
    conversion = rule.conversion
    tokens = (
        boolean_tokens(conversion, rule.string)
        if isinstance(conversion, BooleanRules)
        else (frozenset[str](), frozenset[str]())
    )

    def prepare(cell: object) -> dict[str, str | None]:
        original = original_value(cell)
        if original is None:
            return _cell(CellState.ORIGINAL_NULL)
        kind, value = original.kind, original.value
        if kind is ValueKind.EXCEL_ERROR:
            return _cell(CellState.EXCEL_ERROR, reason=CellState.EXCEL_ERROR)
        if kind in _TEXT and isinstance(value, str):
            reason = _null_reason(value, nulls) if nulls else None
            if reason is not None:
                return _cell(CellState.NORMALIZED_NULL, reason=reason)
            trimmed = transform_text(value, rule.string)
            if trimmed in transformed_literals:
                return _cell(CellState.NORMALIZED_NULL, reason="TRANSFORMED_NULL_TOKEN")
            if conversion is None:
                return _cell(
                    CellState.PREPARED if trimmed != value else CellState.ORIGINAL,
                    kind=kind,
                    value=trimmed,
                    key=f"{kind}:{trimmed}",
                )
            value = trimmed
        try:
            if conversion is None:
                return _cell(
                    CellState.ORIGINAL,
                    kind=kind,
                    value=str(value).lower() if isinstance(value, bool) else value,
                )
            if isinstance(conversion, BooleanRules):
                boolean = str(_bool_value(kind, value, conversion, tokens)).lower()
                return _cell(
                    CellState.PREPARED, kind="boolean", value=boolean, key=f"boolean:{boolean}"
                )
            if isinstance(conversion, NumericRules):
                if not isinstance(value, str) or kind not in (*_TEXT, *_NUMERIC):
                    raise ConversionIssue("UNSUPPORTED_INPUT_KIND")
                exact: Decimal = numeric_value(value, conversion, native=kind in _NUMERIC)
                return _cell(
                    CellState.PREPARED,
                    kind=conversion.target.lower(),
                    value=str(exact),
                    key=f"number:{exact}",
                )
            if not isinstance(value, str):
                raise ConversionIssue("UNSUPPORTED_INPUT_KIND")
            storage = str(cell.get("stored_type", "")) if isinstance(cell, dict) else ""
            stamp, grammar = temporal_value(value, conversion, kind, storage, epoch)
            if isinstance(stamp, datetime):
                if stamp.tzinfo is not None:
                    iso = stamp.astimezone(UTC).isoformat(timespec="microseconds")
                    return _cell(
                        CellState.PREPARED,
                        kind="instant",
                        value=stamp.isoformat(timespec="microseconds"),
                        key=f"instant:{iso}",
                        grammar=grammar,
                    )
                local = stamp.isoformat(timespec="microseconds")
                return _cell(
                    CellState.PREPARED,
                    kind="datetime",
                    value=local,
                    key=f"local:{local}",
                    grammar=grammar,
                )
            day = stamp.isoformat()
            return _cell(
                CellState.PREPARED, kind="date", value=day, key=f"date:{day}", grammar=grammar
            )
        except ConversionIssue as error:
            return _cell(CellState.FAILED, reason=str(error))

    return prepare


@dataclass(frozen=True, slots=True)
class PreparedColumn:
    rule: EffectiveRule
    _cells: pl.DataFrame = field(repr=False)

    @property
    def cells(self) -> pl.DataFrame:
        return self._cells.clone()

    @property
    def failure_count(self) -> int:
        return int(self._cells["state"].is_in(_FAILURES).sum())

    @property
    def observed_formats(self) -> tuple[str, ...]:
        return tuple(self._cells["format"].drop_nulls().unique().sort().to_list())


@dataclass(frozen=True, slots=True)
class PreparedDataset[Options]:
    dataset: Dataset[Options]
    columns: tuple[PreparedColumn, ...]

    @property
    def version(self) -> UUID:
        return self.dataset.identity.version

    @property
    def record_ids(self) -> pl.Series:
        return self.dataset.lineage["record_id"]

    def column(self, internal_id: str) -> PreparedColumn | None:
        return next(
            (column for column in self.columns if column.rule.column.internal_id == internal_id),
            None,
        )

    def diagnostic_page(self, internal_id: str, offset: int, length: int) -> pl.DataFrame:
        if offset < 0 or not 1 <= length <= 100:
            raise ValueError("Select a nonnegative offset and up to 100 diagnostic records.")
        column = self.column(internal_id)
        if column is None:
            raise ValueError("Select a column in the current preparation.")
        cells = column.cells.with_row_index("_row")
        failures = cells.filter(pl.col("state").is_in(_FAILURES)).slice(offset, length)
        indexes = failures["_row"]
        return (
            self.dataset.lineage[indexes]
            .hstack(failures.select("state", "reason"))
            .with_columns(
                self.dataset.values[internal_id].gather(indexes).alias("original"),
                pl.lit(column.rule.conversion.target if column.rule.conversion else None).alias(
                    "expected_type"
                ),
            )
        )


def prepare_columns[Options](
    dataset: Dataset[Options],
    rules: tuple[EffectiveRule, ...],
    *,
    epoch: str,
    limits: NormalizationLimits = NormalizationLimits(),
    evidence_columns: frozenset[str] = frozenset(),
) -> PreparedDataset[Options]:
    """Evaluate all admitted values for active rules, preserving original row order."""
    selected = tuple(
        rule
        for rule in rules
        if rule.roles and (rule.changes_values or rule.column.internal_id in evidence_columns)
    )
    names = tuple(rule.column.internal_id for rule in selected)
    if not names:
        return PreparedDataset(dataset, ())
    if len(names) != len(set(names)) or any(
        rule.column.version != dataset.identity.version for rule in selected
    ):
        raise ValueError("Normalization rules do not match this dataset version.")
    values = dataset.values.select(names)
    # Reserve expansion for Unicode forms, case and two prepared text projections.
    factor = 96 if any(rule.string.unicode for rule in selected) else 20
    cells = values.height * values.width
    if (
        cells > limits.component_cells
        or factor * values.estimated_size() + cells * 512 > limits.work_bytes
    ):
        raise NormalizationLimit(
            "Exact normalization exceeds its work budget. Reduce the input or rule scope."
        )
    return PreparedDataset(
        dataset,
        tuple(
            PreparedColumn(
                rule,
                values.select(
                    pl.col(rule.column.internal_id)
                    .map_elements(
                        _value_kernel(rule, epoch),
                        return_dtype=_CELLS,
                        skip_nulls=False,
                    )
                    .alias("_cell")
                ).unnest("_cell"),
            )
            for rule in selected
        ),
    )
