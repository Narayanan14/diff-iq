"""Typed, page-independent investigation scopes over immutable result relations."""

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from math import ceil, floor
from re import escape
from typing import Literal
from uuid import UUID

import polars as pl

from diffiq.domain.comparison_evaluation import Outcome, RuleResult
from diffiq.domain.comparison_operands import decode_semantic
from diffiq.domain.dataset import ValueKind
from diffiq.domain.deduplication import CONVERSION_FAILED, EXCEL_ERROR, MISSING_KEY
from diffiq.domain.mapping import ColumnPair
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.paired_matching import CELL_OUTCOMES
from diffiq.domain.reconciliation import ReconciliationResult
from diffiq.domain.sources import Side
from diffiq.services.investigation_evidence import (
    MISMATCH_CODES,
    VALUE_WINDOW,
    DetailPage,
    bounded,
    check_page,
    error_masks,
    ledger,
    side_index,
)


class Category(StrEnum):
    ALL = "All comparison units"
    PAIRED = "All paired records"
    ORIGINALS = "All original records"
    MISMATCH = "Mismatched records"
    EXACT = "Exact matches"
    RULES = "Matches with rules"
    SOURCE_ONLY = "Source only"
    TARGET_ONLY = "Target only"
    ERROR_PAIRS = "Retained conversion-error pairs"
    ERRORS = "Conversion diagnostics"
    QUALITY = "Quality exclusions"
    INVALID_KEY = "Invalid keys"
    DUPLICATE_EXCLUDED = "Excluded duplicate keys"
    DUPLICATE_UNRESOLVED = "Unresolved duplicate keys"
    DEDUPLICATION = "Deduplication audit"
    COLUMN = "Comparison column"
    UNMATCHED = "Unmatched occurrences"


class SortBy(StrEnum):
    REFERENCE = "Original order"
    KEY = "Reconciliation key"
    MISMATCHES = "Mismatch count"
    MAGNITUDE = "Numeric difference magnitude"


class EntryKind(StrEnum):
    PAIR = "Pair"
    ORIGINAL = "Original"
    SIGNATURE = "Signature group"


class GroupKind(StrEnum):
    SIGNATURE = "Occurrence contributors"
    DUPLICATE = "Reconciliation duplicate contributors"
    DEDUPLICATION = "Deduplication contributors"


@dataclass(frozen=True, slots=True)
class GroupSelection:
    kind: GroupKind
    reference: int
    side: Side | None = None


@dataclass(frozen=True, slots=True)
class InvestigationQuery:
    category: Category
    side: Side | None = None
    search: str = ""
    record_outcome: RecordOutcome | None = None
    column: ColumnPair | None = None
    cell_outcome: Outcome | None = None
    mismatched_column: bool = False
    min_mismatches: int | None = None
    max_mismatches: int | None = None
    min_difference: Fraction | None = None
    max_difference: Fraction | None = None
    sort: SortBy = SortBy.REFERENCE
    descending: bool = False
    group: GroupSelection | None = None
    source_record: int | None = None
    target_record: int | None = None


@dataclass(frozen=True, slots=True)
class ResultScope:
    execution_id: UUID
    query: InvestigationQuery


@dataclass(frozen=True, slots=True)
class Entry:
    kind: EntryKind
    reference: int
    outcome: RecordOutcome | None = None
    source_id: int | None = None
    target_id: int | None = None
    mismatches: int | None = None
    cell_outcome: Outcome | None = None
    signed_difference: Fraction | None = None
    source_occurrences: int | None = None
    target_occurrences: int | None = None
    exact_matches: int | None = None
    rule_matches: int | None = None
    source_only: int | None = None
    target_only: int | None = None
    matching_contributors: int | None = None


@dataclass(frozen=True, slots=True)
class InvestigationPage:
    scope: ResultScope
    entries: tuple[Entry, ...]
    total: int


_PAIR_CATEGORIES = {
    Category.PAIRED,
    Category.MISMATCH,
    Category.EXACT,
    Category.RULES,
    Category.ERROR_PAIRS,
    Category.COLUMN,
}
_OUTCOMES = {
    Category.MISMATCH: RecordOutcome.MISMATCH,
    Category.EXACT: RecordOutcome.EXACT,
    Category.RULES: RecordOutcome.RULES,
    Category.ERROR_PAIRS: RecordOutcome.ERROR,
    Category.SOURCE_ONLY: RecordOutcome.SOURCE_ONLY,
    Category.TARGET_ONLY: RecordOutcome.TARGET_ONLY,
    Category.INVALID_KEY: RecordOutcome.INVALID_KEY,
    Category.DUPLICATE_EXCLUDED: RecordOutcome.DUPLICATE_EXCLUDED,
    Category.DUPLICATE_UNRESOLVED: RecordOutcome.DUPLICATE_UNRESOLVED,
}
_GROUP_COUNTERS = (
    "source_occurrences",
    "target_occurrences",
    "exact_matches",
    "rule_matches",
    "source_only",
    "target_only",
)
_KEY_CATEGORIES = {Category.INVALID_KEY, Category.DUPLICATE_EXCLUDED, Category.DUPLICATE_UNRESOLVED}
# The expensive lane handles one column only and may allocate exact Python magnitudes.
_EXACT_WORK_BYTES = 128 * 1024 * 1024


def _check_exact_work(frame: pl.DataFrame) -> None:
    if frame.estimated_size() * 4 + frame.height * 1024 > _EXACT_WORK_BYTES:
        raise ValueError(
            "This exact-value query exceeds the work budget. Narrow its filters first."
        )


def _column(result: ReconciliationResult, query: InvestigationQuery) -> int | None:
    for lower, upper in (
        (query.min_mismatches, query.max_mismatches),
        (query.min_difference, query.max_difference),
    ):
        if lower is not None and upper is not None and lower > upper:
            raise ValueError("The lower filter bound must not exceed the upper bound.")
    if any(
        bound is not None and bound < 0 for bound in (query.min_mismatches, query.max_mismatches)
    ):
        raise ValueError("Mismatch counts must be nonnegative.")
    if len(query.search) > 256:
        raise ValueError("Search accepts up to 256 characters.")
    if query.category in _KEY_CATEGORIES or query.sort is SortBy.KEY:
        if not result.plan.keys:
            raise ValueError("Reconciliation keys are unavailable in this mode.")
    paired_only = (
        query.category
        in {Category.PAIRED, Category.MISMATCH, Category.ERROR_PAIRS, Category.COLUMN}
        or query.sort in {SortBy.MISMATCHES, SortBy.MAGNITUDE}
        or query.min_mismatches is not None
        or query.max_mismatches is not None
    )
    if (
        result.paired is None
        and paired_only
        or result.keyless is None
        and query.category is Category.UNMATCHED
    ):
        raise ValueError("The requested category or sort is unavailable in this mode.")
    needs_column = (
        query.category is Category.COLUMN
        or query.cell_outcome is not None
        or query.mismatched_column
        or query.min_difference is not None
        or query.max_difference is not None
        or query.sort is SortBy.MAGNITUDE
    )
    if query.column is None and not needs_column:
        return None
    if result.paired is not None:
        for index, (mapping, _) in enumerate(result.plan.rules):
            if mapping == query.column:
                return index
    raise ValueError("Select an ordinary comparison column from this paired execution.")


def _keys(result: ReconciliationResult, side: Side) -> pl.DataFrame:
    population = result.preparation.populations[side_index(side)]
    keys, excluded = population.keys, population.excluded_keys
    if keys is None:
        raise ValueError("This execution has no reconciliation keys.")
    return keys if excluded is None else pl.concat([keys, excluded])


def _search_ids(result: ReconciliationResult, side: Side, term: str) -> pl.DataFrame:
    item = (result.plan.source, result.plan.target)[side_index(side)]
    lineage = item.original.lineage
    names = ["record_id"]
    names += [
        name
        for name in ("worksheet_row", "original_record", "line_start", "line_end")
        if name in lineage.columns
    ]
    ids = lineage.filter(
        pl.any_horizontal(
            pl.col(name).cast(pl.String).str.contains(term, literal=True) for name in names
        )
    ).select("record_id")
    if result.plan.keys:
        keys = _keys(result, side)
        pattern = "(?i)" + escape(term)
        values = [
            pl.col(name).str.split_exact(":", 1).struct.field("field_1")
            for name in keys.columns[1:]
        ]
        if " | " in term:
            _check_exact_work(keys)
            key_match = pl.concat_str(values, separator=" | ").str.contains(pattern)
        else:
            key_match = pl.any_horizontal(value.str.contains(pattern) for value in values)
        key_ids = keys.filter(key_match).select("record_id")
        prepared = result.preparation.prepared[side_index(side)]
        raw_columns = prepared.dataset.values
        component_match = pl.repeat(False, lineage.height, dtype=pl.Boolean, eager=True)
        for mapping in result.plan.keys:
            binding = mapping.source if side is Side.SOURCE else mapping.target
            raw = raw_columns[binding.internal_id]
            if raw.dtype != pl.String:
                raw = raw.struct.field("text").fill_null(raw.struct.field("lexical"))
            column = prepared.column(binding.internal_id)
            assert column is not None
            component_match |= (
                raw.str.contains(pattern) | column.cells["value"].str.contains(pattern)
            ).fill_null(False)
        original_ids = lineage.filter(component_match).select("record_id")
        ids = pl.concat([ids, key_ids, original_ids]).unique()
    return ids


def _duplicate_ids(result: ReconciliationResult, group: GroupSelection, side: Side) -> pl.DataFrame:
    if group.side is None or not result.plan.keys:
        raise ValueError("Select a keyed duplicate original.")
    anchor = ledger(result, group.side).filter(pl.col("record_id") == group.reference)
    if anchor.height != 1 or anchor["outcome"].item() not in (
        RecordOutcome.DUPLICATE_EXCLUDED,
        RecordOutcome.DUPLICATE_UNRESOLVED,
    ):
        raise ValueError("Select an excluded or unresolved duplicate original.")
    keys = (
        _keys(result, group.side).filter(pl.col("record_id") == group.reference).drop("record_id")
    )
    return _keys(result, side).join(keys, on=keys.columns, how="semi").select("record_id")


def _originals(result: ReconciliationResult, query: InvestigationQuery, side: Side) -> pl.DataFrame:
    rows = ledger(result, side)
    category, group = query.category, query.group
    if group is not None:
        if group.kind is GroupKind.SIGNATURE:
            if result.keyless is None or not 0 <= group.reference < result.keyless.groups.height:
                raise ValueError("Select an occurrence group from this execution.")
            rows = rows.filter(pl.col("group_id") == group.reference)
        elif group.kind is GroupKind.DUPLICATE:
            rows = rows.join(_duplicate_ids(result, group, side), on="record_id", how="semi")
        else:
            if group.side is None:
                raise ValueError("Select the dataset side for deduplication contributors.")
            audit = result.preparation.audits[side_index(side)].investigation_rows()
            ids = audit.filter(pl.col("group") == group.reference).select("record_id")
            rows = (
                rows.join(ids, on="record_id", how="semi") if group.side is side else rows.head(0)
            )
    elif category in _OUTCOMES:
        rows = rows.filter(pl.col("outcome") == _OUTCOMES[category])
    elif category is Category.QUALITY:
        rows = rows.filter(~pl.col("eligible") & (pl.col("outcome") != RecordOutcome.DEDUPLICATED))
    elif category is Category.DEDUPLICATION:
        audit = result.preparation.audits[side_index(side)].investigation_rows()
        rows = rows.join(
            audit.filter(
                pl.col("reason").is_in(
                    [
                        "DUPLICATE_REMOVED",
                        "STRATEGY_SURVIVOR",
                        "ORDERING_ERROR_GROUP",
                        "ORDERING_TIE",
                        MISSING_KEY,
                        EXCEL_ERROR,
                        CONVERSION_FAILED,
                    ]
                )
            ).select("record_id"),
            on="record_id",
            how="semi",
        )
    elif category is Category.ERRORS:
        count = result.preparation.prepared[side_index(side)].dataset.row_count
        affected = pl.repeat(False, count, dtype=pl.Boolean, eager=True)
        for _, mask in error_masks(result, side):
            affected = affected | mask
        rows = rows.filter(affected)
    elif category is Category.ALL:
        rows = rows.filter(pl.col("pair_id").is_null() & pl.col("eligible"))
    if query.search.strip():
        rows = rows.join(
            _search_ids(result, side, query.search.strip().lower()), on="record_id", how="semi"
        )
    return rows.select(
        pl.lit(EntryKind.ORIGINAL.value).alias("kind"),
        pl.col("record_id").alias("reference"),
        pl.col("record_id").alias(f"{side.value.lower()}_id"),
        pl.col("outcome").cast(pl.String),
    )


def _numeric_tokens(
    result: ReconciliationResult, index: int, side: Side, positions: pl.Series
) -> pl.Series:
    pair = result.plan.rules[index][0]
    binding = pair.source if side is Side.SOURCE else pair.target
    column = result.preparation.prepared[side_index(side)].column(binding.internal_id)
    assert column is not None
    cells = column.cells[positions]
    return cells.select(
        pl.when(pl.col("kind").is_in([ValueKind.INTEGER, ValueKind.DECIMAL]))
        .then(pl.col("value"))
        .alias(side.value.lower())
    ).to_series()


def _numeric_projection(
    result: ReconciliationResult, rows: pl.DataFrame, query: InvestigationQuery, column: int
) -> pl.DataFrame:
    values = (
        rows.select("reference")
        .hstack(
            [
                _numeric_tokens(result, column, side, rows[f"{side.value.lower()}_position"])
                for side in (Side.SOURCE, Side.TARGET)
            ]
        )
        .drop_nulls(["source", "target"])
    )
    if values.select(
        pl.all_horizontal(
            pl.col(name).str.contains(r"^[+-]?[0-9]{1,17}$") for name in ("source", "target")
        ).all()
    ).item():
        # The lexical bound makes both subtraction and absolute value safe in Int64.
        delta = pl.col("_delta")
        numeric = values.select(
            "reference",
            (pl.col("target").cast(pl.Int64) - pl.col("source").cast(pl.Int64)).alias("_delta"),
        )
        if query.min_difference is not None:
            lower = max(-(10**18), min(10**18, ceil(query.min_difference)))
            numeric = numeric.filter(delta >= lower)
        if query.max_difference is not None:
            upper = max(-(10**18), min(10**18, floor(query.max_difference)))
            numeric = numeric.filter(delta <= upper)
        numeric = numeric.select(
            "reference",
            delta.cast(pl.String).alias("signed_difference"),
            delta.abs().alias("_magnitude"),
        )
    else:
        numeric = _fraction_differences(values, query)
    how: Literal["inner", "left"] = (
        "inner" if query.min_difference is not None or query.max_difference is not None else "left"
    )
    return rows.join(numeric, on="reference", how=how, maintain_order="left")


def _fraction_differences(values: pl.DataFrame, query: InvestigationQuery) -> pl.DataFrame:
    _check_exact_work(values)
    retained = []
    magnitudes: set[Fraction] = set()
    for reference, source, target in values.iter_rows():
        delta = Fraction(target) - Fraction(source)
        if query.min_difference is not None and delta < query.min_difference:
            continue
        if query.max_difference is not None and delta > query.max_difference:
            continue
        magnitude = abs(delta)
        magnitudes.add(magnitude)
        retained.append((reference, str(delta), magnitude))
    ranks = {value: rank for rank, value in enumerate(sorted(magnitudes))}
    return pl.DataFrame(
        ((reference, delta, ranks[magnitude]) for reference, delta, magnitude in retained),
        schema={"reference": pl.UInt32, "signed_difference": pl.String, "_magnitude": pl.UInt32},
        orient="row",
    )


def _pairs(
    result: ReconciliationResult, query: InvestigationQuery, column: int | None
) -> pl.DataFrame:
    assert result.paired is not None
    rows = result.paired.pairs.rename(
        {"pair_id": "reference", "source_record_id": "source_id", "target_record_id": "target_id"}
    ).with_columns(pl.lit(EntryKind.PAIR.value).alias("kind"))
    outcome = _OUTCOMES.get(query.category)
    if outcome is not None:
        rows = rows.filter(pl.col("outcome") == outcome)
    if query.record_outcome is not None:
        rows = rows.filter(pl.col("outcome") == query.record_outcome)
    for name, reference in (("source_id", query.source_record), ("target_id", query.target_record)):
        if reference is not None:
            rows = rows.filter(pl.col(name) == reference)
    if query.search.strip():
        matching = [
            rows.join(
                _search_ids(result, side, query.search.strip().lower()),
                left_on=f"{side.value.lower()}_id",
                right_on="record_id",
                how="semi",
            ).select("reference")
            for side in (Side.SOURCE, Side.TARGET)
        ]
        rows = rows.join(pl.concat(matching).unique(), on="reference", how="semi")
    codes = result.paired.cell_codes[rows["reference"]]
    rows = rows.with_columns(
        codes.select(
            pl.sum_horizontal(
                pl.col(name).is_in(MISMATCH_CODES).cast(pl.UInt32) for name in codes.columns[1:]
            ).alias("mismatches")
        ).to_series()
    )
    if column is not None:
        rows = rows.with_columns(codes[f"column_{column}"].alias("cell_outcome"))
        if query.cell_outcome is not None:
            rows = rows.filter(pl.col("cell_outcome") == CELL_OUTCOMES.index(query.cell_outcome))
        if query.mismatched_column:
            rows = rows.filter(pl.col("cell_outcome").is_in(MISMATCH_CODES))
    for bound, lower in ((query.min_mismatches, True), (query.max_mismatches, False)):
        if bound is not None:
            count = pl.col("mismatches")
            rows = rows.filter(count >= bound if lower else count <= bound)
    if column is not None and (
        query.min_difference is not None
        or query.max_difference is not None
        or query.sort is SortBy.MAGNITUDE
    ):
        rows = _numeric_projection(result, rows, query, column)
    return rows.drop("basis", "source_position", "target_position")


def _signatures(result: ReconciliationResult, query: InvestigationQuery) -> pl.DataFrame:
    assert result.keyless is not None
    groups = result.keyless.groups.select("group_id", *_GROUP_COUNTERS)
    category_filters = {
        Category.UNMATCHED: (pl.col("source_only") + pl.col("target_only")) > 0,
        Category.SOURCE_ONLY: pl.col("source_only") > 0,
        Category.TARGET_ONLY: pl.col("target_only") > 0,
        Category.EXACT: pl.col("exact_matches") > 0,
        Category.RULES: pl.col("rule_matches") > 0,
    }
    if query.category in category_filters:
        groups = groups.filter(category_filters[query.category])
    term = query.search.strip().lower()
    if term or query.side is not None or query.record_outcome is not None:
        ids = []
        for side in (Side.SOURCE, Side.TARGET):
            if query.side is not None and query.side is not side:
                continue
            contributors = ledger(result, side).filter(pl.col("group_id").is_not_null())
            if term:
                contributors = contributors.join(
                    _search_ids(result, side, term), on="record_id", how="semi"
                )
            if query.record_outcome is not None:
                contributors = contributors.filter(pl.col("outcome") == query.record_outcome)
            ids.append(contributors.select("group_id"))
        matches = pl.concat(ids).group_by("group_id").len(name="matching_contributors")
        groups = groups.join(matches, on="group_id", how="inner")
    return groups.rename({"group_id": "reference"}).with_columns(
        pl.lit(EntryKind.SIGNATURE.value).alias("kind")
    )


def _sort_keys(result: ReconciliationResult, rows: pl.DataFrame) -> tuple[pl.DataFrame, list[str]]:
    names: list[str] = []
    if not result.plan.keys:
        raise ValueError("Reconciliation keys are unavailable in this mode.")
    scratch = rows.height * (64 + 32 * len(result.plan.keys))
    for side in (Side.SOURCE, Side.TARGET):
        ref = f"{side.value.lower()}_id"
        if ref in rows.columns:
            keys = _keys(result, side)
            scratch += 4 * int(keys.estimated_size())
            if scratch > _EXACT_WORK_BYTES:
                raise ValueError("This key sort exceeds the work budget. Narrow its filters first.")
            names = keys.columns[1:]
            rows = rows.join(
                keys.rename({name: f"{side.value.lower()}_{name}" for name in names}),
                left_on=ref,
                right_on="record_id",
                how="left",
                maintain_order="left",
            )
    for name in names:
        choices = [
            f"{side.value.lower()}_{name}"
            for side in (Side.SOURCE, Side.TARGET)
            if f"{side.value.lower()}_{name}" in rows.columns
        ]
        values = rows.select(pl.coalesce(choices).alias(name))
        _check_exact_work(values)
        tokens = values[name].drop_nulls().unique().to_list()

        def sort_key(token: str) -> tuple[str, Fraction | str | bool]:
            value = decode_semantic(token)
            assert value is not None
            return value.domain, value.value

        order = sorted(tokens, key=sort_key)
        ranks = pl.DataFrame({name: order}, schema={name: pl.String}).with_row_index(f"{name}_rank")
        rows = rows.with_columns(values[name]).join(ranks, on=name, how="left").drop(name, *choices)
    return rows, [f"{name}_rank" for name in names]


def scoped_relation(result: ReconciliationResult, scope: ResultScope) -> pl.DataFrame:
    """Return narrow, ordered identities for the entire scope, independent of display pages."""
    if result.plan.attempt_id != scope.execution_id:
        raise ValueError("This scope belongs to a different execution.")
    query = scope.query
    column = _column(result, query)
    category = query.category
    if (
        query.group is None
        and result.keyless is not None
        and category
        in {
            Category.ALL,
            Category.EXACT,
            Category.RULES,
            Category.SOURCE_ONLY,
            Category.TARGET_ONLY,
            Category.UNMATCHED,
        }
    ):
        rows = _signatures(result, query)
    else:
        frames = []
        if query.group is None and category in _PAIR_CATEGORIES | {Category.ALL}:
            frames.append(_pairs(result, query, column))
        paired_filters = (
            column is not None
            or query.sort in (SortBy.MISMATCHES, SortBy.MAGNITUDE)
            or query.min_mismatches is not None
            or query.max_mismatches is not None
        )
        if category not in _PAIR_CATEGORIES and not paired_filters:
            for side in (Side.SOURCE, Side.TARGET):
                if query.side is None or query.side is side:
                    frames.append(_originals(result, query, side))
        if not frames:
            raise ValueError("Pair and cell filters require a paired-record scope.")
        rows = pl.concat(frames, how="diagonal_relaxed")
        if query.record_outcome is not None:
            rows = rows.filter(pl.col("outcome") == query.record_outcome)
    if query.sort is SortBy.KEY:
        rows, keys = _sort_keys(result, rows)
    else:
        keys = {
            SortBy.REFERENCE: [],
            SortBy.MISMATCHES: ["mismatches"],
            SortBy.MAGNITUDE: ["_magnitude"],
        }[query.sort]
    ties = [
        name for name in ("kind", "source_id", "target_id", "reference") if name in rows.columns
    ]
    return rows.sort(
        [*keys, *ties],
        descending=[query.descending] * len(keys) + [False] * len(ties),
        nulls_last=True,
    )


def investigation_page(
    result: ReconciliationResult, scope: ResultScope, offset: int, limit: int
) -> InvestigationPage:
    check_page(offset, limit)
    rows = scoped_relation(result, scope)
    entries = []
    for row in rows.slice(offset, limit).iter_rows(named=True):
        code = row.get("cell_outcome")
        difference = row.get("signed_difference")
        entries.append(
            Entry(
                EntryKind(row["kind"]),
                row["reference"],
                RecordOutcome(row["outcome"]) if row.get("outcome") else None,
                row.get("source_id"),
                row.get("target_id"),
                row.get("mismatches"),
                CELL_OUTCOMES[code] if code is not None else None,
                Fraction(difference) if difference is not None else None,
                **{
                    name: row[name]
                    for name in (*_GROUP_COUNTERS, "matching_contributors")
                    if name in row
                },
            )
        )
    return InvestigationPage(scope, bounded(tuple(entries), rows.height).items, rows.height)


def column_cells(
    result: ReconciliationResult, mapping: ColumnPair, pair_ids: tuple[int, ...]
) -> DetailPage[RuleResult]:
    if len(pair_ids) > 100:
        raise ValueError("Select at most 100 pairs for column detail.")
    column = _column(result, InvestigationQuery(Category.COLUMN, column=mapping))
    assert column is not None
    return bounded((result.explain_cell(pair_id, column) for pair_id in pair_ids), len(pair_ids))


def signature_fields(
    result: ReconciliationResult, group_id: int, offset: int, limit: int
) -> DetailPage[tuple[ColumnPair, str]]:
    check_page(offset, limit)
    if result.keyless is None or not 0 <= group_id < result.keyless.groups.height:
        raise ValueError("Select an occurrence group from this execution.")
    group = result.keyless.groups
    fields = (
        (pair, str(group[f"signature_{index}"][group_id]))
        for index, (pair, _) in enumerate(result.plan.rules[offset : offset + limit], start=offset)
    )
    return bounded(fields, len(result.plan.rules))


def signature_window(
    result: ReconciliationResult, group_id: int, column: int, offset: int
) -> tuple[str, int]:
    if (
        result.keyless is None
        or not 0 <= group_id < result.keyless.groups.height
        or not 0 <= column < len(result.plan.rules)
        or offset < 0
    ):
        raise ValueError("Select a valid occurrence group, signature column and character offset.")
    value = str(result.keyless.groups[f"signature_{column}"][group_id])
    return value[offset : offset + VALUE_WINDOW], len(value)
