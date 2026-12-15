"""Read projections for one-sided, occurrence and data-quality investigation."""

from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

import polars as pl

from diffiq.domain.deduplication import CONVERSION_FAILED, EXCEL_ERROR, MISSING_KEY
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.normalization import Role
from diffiq.domain.normalization_prepare import CellState
from diffiq.domain.reconciliation import ReconciliationResult
from diffiq.domain.result_quality import is_primary_error
from diffiq.domain.sources import Side
from diffiq.services.investigation_evidence import (
    RecordRef,
    bounded,
    error_masks,
    ledger,
    reference_at,
    side_index,
    working_position,
)
from diffiq.services.investigation_pairs import (
    KeyComponent,
    OperandPreview,
    ProjectionPage,
    ProjectionScope,
    check_scope,
    key_components,
    operand,
    preview,
)
from diffiq.services.investigation_queries import (
    SortBy,
    _check_exact_work,
    _keys,
    _search_ids,
    _sort_keys,
)


class OriginalView(StrEnum):
    UNMATCHED = "Unmatched records"
    INVALID_KEYS = "Invalid keys"
    DEDUPLICATION = "Deduplication audit"
    TRACEABILITY = "Original record traceability"
    OCCURRENCE_CONTRIBUTORS = "Occurrence contributors"
    SURPLUS_CONTRIBUTORS = "Surplus contributors"
    DUPLICATE_CONTRIBUTORS = "Duplicate contributors"


@dataclass(frozen=True, slots=True)
class OriginalQuery:
    view: OriginalView
    side: Side | None = None
    search: str = ""
    record_id: int | None = None
    outcome: RecordOutcome | None = None
    group_id: int | None = None
    duplicate: "DuplicateRef | None" = None
    sort: SortBy = SortBy.REFERENCE
    descending: bool = False


@dataclass(frozen=True, slots=True)
class DiagnosticQuery:
    side: Side | None = None
    search: str = ""
    column: ColumnBinding | None = None
    record_id: int | None = None
    outcome: RecordOutcome | None = None


@dataclass(frozen=True, slots=True)
class DiagnosticRow:
    reference: RecordRef
    keys: tuple[KeyComponent, ...]
    column: ColumnBinding
    value: OperandPreview
    expected_type: str | None
    reason: str
    reason_code: str | None
    roles: tuple[Role, ...]
    primary_roles: tuple[Role, ...]
    record_outcome: RecordOutcome


@dataclass(frozen=True, slots=True)
class DiagnosticPage:
    page: ProjectionPage[DiagnosticQuery, DiagnosticRow]
    affected_records: int


@dataclass(frozen=True, slots=True)
class KeyIssue:
    column: ColumnBinding
    reason: str


@dataclass(frozen=True, slots=True)
class DeduplicationDecision:
    group_id: int | None
    retained_record_id: int | None
    removed: bool
    reason: str


@dataclass(frozen=True, slots=True)
class OriginalRow:
    reference: RecordRef
    keys: tuple[KeyComponent, ...]
    outcome: RecordOutcome
    preparation_disposition: str
    eligible: bool
    working_position: int | None
    pair_id: int | None
    group_id: int | None
    key_issues: tuple[KeyIssue, ...]
    deduplication: DeduplicationDecision | None


@dataclass(frozen=True, slots=True)
class DuplicateRef:
    side: Side
    record_id: int


@dataclass(frozen=True, slots=True)
class DuplicateQuery:
    search: str = ""
    status: "DuplicateStatus | None" = None


class DuplicateStatus(StrEnum):
    RESOLVED = "Resolved by matching policy"
    EXCLUDED = "Excluded by duplicate policy"
    UNRESOLVED = "Unresolved residuals"
    SIDE_ONLY = "Side-only duplicate occurrences"


@dataclass(frozen=True, slots=True)
class DuplicateRow:
    reference: DuplicateRef
    keys: tuple[KeyComponent, ...]
    source_occurrences: int
    target_occurrences: int
    paired_count: int
    identical_first: int
    unambiguous_residual: int
    unresolved: int
    excluded: int
    side_only: int
    status: DuplicateStatus


class OccurrenceView(StrEnum):
    ALL = "All groups"
    EXACT = "Groups with exact matches"
    SURPLUS = "Surplus groups"
    RULES = "Groups with rule-based matches"


@dataclass(frozen=True, slots=True)
class OccurrenceQuery:
    view: OccurrenceView
    side: Side | None = None
    search: str = ""


@dataclass(frozen=True, slots=True)
class OccurrenceRow:
    group_id: int
    source_occurrences: int
    target_occurrences: int
    exact_matches: int
    rule_matches: int
    source_surplus: int
    target_surplus: int
    matching_contributors: int | None


_SIDES = (Side.SOURCE, Side.TARGET)
_DEDUP_REASONS = (
    "DUPLICATE_REMOVED",
    "STRATEGY_SURVIVOR",
    "ORDERING_ERROR_GROUP",
    "ORDERING_TIE",
    MISSING_KEY,
    EXCEL_ERROR,
    CONVERSION_FAILED,
)


def _term(search: str) -> str:
    if len(search) > 256:
        raise ValueError("Search accepts up to 256 characters.")
    return search.strip().lower()


def _side_keys(result: ReconciliationResult, side: Side, position: int) -> tuple[KeyComponent, ...]:
    return key_components(
        result, position if side is Side.SOURCE else None, position if side is Side.TARGET else None
    )


def _unmatched(side: Side) -> RecordOutcome:
    return RecordOutcome.SOURCE_ONLY if side is Side.SOURCE else RecordOutcome.TARGET_ONLY


def _find_originals(
    result: ReconciliationResult, side: Side, rows: pl.DataFrame, search: str
) -> pl.DataFrame:
    if not search:
        return rows
    return rows.join(
        _search_ids(result, side, search), on="record_id", how="semi", maintain_order="left"
    )


def _original_rows(
    result: ReconciliationResult,
    query: OriginalQuery,
    side: Side,
    search: str,
    duplicate_key: pl.DataFrame | None,
) -> pl.DataFrame:
    rows = ledger(result, side)
    if query.view in (OriginalView.UNMATCHED, OriginalView.SURPLUS_CONTRIBUTORS):
        rows = rows.filter(pl.col("outcome") == _unmatched(side))
    if query.view is OriginalView.INVALID_KEYS:
        rows = rows.filter(pl.col("outcome") == RecordOutcome.INVALID_KEY)
    if query.view in (OriginalView.OCCURRENCE_CONTRIBUTORS, OriginalView.SURPLUS_CONTRIBUTORS):
        rows = rows.filter(pl.col("group_id") == query.group_id)
    if query.view is OriginalView.DEDUPLICATION:
        audit = result.preparation.audits[side_index(side)].investigation_rows()
        audit = audit.filter(pl.col("reason").is_in(_DEDUP_REASONS))
        if query.group_id is not None:
            audit = audit.filter(pl.col("group") == query.group_id)
        rows = rows.join(audit.select("record_id"), on="record_id", how="semi")
    if duplicate_key is not None:
        ids = _keys(result, side).join(duplicate_key, on=duplicate_key.columns, how="semi")
        rows = rows.join(ids.select("record_id"), on="record_id", how="semi")
    if query.outcome is not None:
        rows = rows.filter(pl.col("outcome") == query.outcome)
    if query.record_id is not None:
        rows = rows.filter(pl.col("record_id") == query.record_id)
    return _find_originals(result, side, rows, search).with_columns(
        pl.lit(side_index(side), dtype=pl.UInt8).alias("side"),
        pl.col("record_id").alias(f"{side.value.lower()}_id"),
    )


def _duplicate_key(result: ReconciliationResult, ref: DuplicateRef) -> pl.DataFrame:
    keys = _keys(result, ref.side).filter(pl.col("record_id") == ref.record_id).drop("record_id")
    if keys.height != 1 or all(
        _keys(result, side).join(keys, on=keys.columns, how="semi").height < 2 for side in _SIDES
    ):
        raise ValueError("Select a duplicate reconciliation group from this execution.")
    return keys


def _key_issues(result: ReconciliationResult, side: Side, position: int) -> tuple[KeyIssue, ...]:
    issues = []
    for mapping in result.plan.keys:
        binding = mapping.source if side is Side.SOURCE else mapping.target
        value = operand(result, side, binding, position)
        if value.state is CellState.EXCEL_ERROR:
            issues.append(KeyIssue(binding, "The original key cell contains an Excel error."))
        elif value.state is CellState.NORMALIZED_NULL:
            issues.append(KeyIssue(binding, "The key component became null during preparation."))
        elif value.state is CellState.ORIGINAL_NULL:
            issues.append(KeyIssue(binding, "The original key component is null."))
    return tuple(issues)


def _decision(result: ReconciliationResult, side: Side, position: int) -> DeduplicationDecision:
    row = result.preparation.audits[side_index(side)].page(position, 1).row(0, named=True)
    return DeduplicationDecision(
        row["group"], row["retained_record_id"], row["removed"], row["reason"]
    )


def original_relation(result: ReconciliationResult, query: OriginalQuery) -> pl.DataFrame:
    view = query.view
    search = _term(query.search)
    if view is OriginalView.UNMATCHED and result.keyless is not None:
        raise ValueError("Use surplus groups and their contributors in keyless mode.")
    if view is OriginalView.INVALID_KEYS and not result.plan.keys:
        raise ValueError("Invalid reconciliation keys are unavailable in this mode.")
    if view in (OriginalView.OCCURRENCE_CONTRIBUTORS, OriginalView.SURPLUS_CONTRIBUTORS):
        if (
            result.keyless is None
            or query.group_id is None
            or not 0 <= query.group_id < result.keyless.groups.height
        ):
            raise ValueError("Select an occurrence group from this execution.")
    elif query.group_id is not None and (
        view is not OriginalView.DEDUPLICATION or query.side is None
    ):
        raise ValueError("Select the side for a deduplication group.")
    if (view is OriginalView.DUPLICATE_CONTRIBUTORS) != (query.duplicate is not None):
        raise ValueError("Select a reconciliation duplicate group for contributor inspection.")
    key = None if query.duplicate is None else _duplicate_key(result, query.duplicate)
    rows = pl.concat(
        [
            _original_rows(result, query, side, search, key)
            for side in _SIDES
            if query.side is None or query.side is side
        ],
        how="diagonal_relaxed",
    )
    order: list[str] = []
    if query.sort is SortBy.KEY:
        rows, order = _sort_keys(result, rows)
    elif query.sort is not SortBy.REFERENCE:
        raise ValueError("Sort originals by original reference or reconciliation key.")
    rows = rows.sort(
        [*order, "side", "original_position"],
        descending=[query.descending] * len(order) + [False, query.descending and not order],
        nulls_last=True,
    )

    return rows


def original_projection(
    result: ReconciliationResult, scope: ProjectionScope[OriginalQuery], offset: int, limit: int
) -> ProjectionPage[OriginalQuery, OriginalRow]:
    check_scope(result, scope, offset, limit)
    view = scope.query.view
    rows = original_relation(result, scope.query)

    def hydrate() -> Iterator[OriginalRow]:
        for row in rows.slice(offset, limit).iter_rows(named=True):
            side = _SIDES[row["side"]]
            position = row["original_position"]
            outcome = RecordOutcome(row["outcome"])
            yield OriginalRow(
                reference_at(result, side, position),
                _side_keys(result, side, position),
                outcome,
                row["disposition"],
                row["eligible"],
                working_position(result, side, position),
                row.get("pair_id"),
                row.get("group_id"),
                _key_issues(result, side, position) if outcome is RecordOutcome.INVALID_KEY else (),
                _decision(result, side, position)
                if view in (OriginalView.DEDUPLICATION, OriginalView.TRACEABILITY)
                else None,
            )

    return ProjectionPage(scope, bounded(hydrate(), rows.height).items, rows.height, offset)


def _duplicate_status() -> pl.Expr:
    return (
        pl.when(pl.col("excluded") > 0)
        .then(pl.lit(DuplicateStatus.EXCLUDED.value))
        .when(pl.col("unresolved") > 0)
        .then(pl.lit(DuplicateStatus.UNRESOLVED.value))
        .when(pl.col("paired_count") > 0)
        .then(pl.lit(DuplicateStatus.RESOLVED.value))
        .otherwise(pl.lit(DuplicateStatus.SIDE_ONLY.value))
        .alias("status")
    )


def duplicate_relation(
    result: ReconciliationResult, search: str, *, include_key_columns: bool = False
) -> pl.DataFrame:
    assert result.paired is not None
    sides = []
    pairs = result.paired.pairs.select("pair_id", "basis")
    for side in _SIDES:
        keys = _keys(result, side)
        _check_exact_work(keys)
        rows = keys.join(ledger(result, side), on="record_id").join(pairs, on="pair_id", how="left")
        rows = rows.with_columns(pl.lit(side_index(side)).alias("side"))
        if search:
            matching = _search_ids(result, side, search)["record_id"]
            rows = rows.with_columns(pl.col("record_id").is_in(matching.implode()).alias("found"))
        sides.append(rows)
    key_names = [f"key_{i}" for i in range(len(result.plan.keys))]
    group = (
        pl.concat(sides)
        .group_by(key_names)
        .agg(
            (pl.col("side") == 0).sum().alias("source_occurrences"),
            (pl.col("side") == 1).sum().alias("target_occurrences"),
            pl.col("record_id").filter(pl.col("side") == 0).min().alias("source_ref"),
            pl.col("record_id").filter(pl.col("side") == 1).min().alias("target_ref"),
            (pl.col("pair_id").is_not_null() & (pl.col("side") == 0)).sum().alias("paired_count"),
            ((pl.col("basis") == "IDENTICAL_FIRST") & (pl.col("side") == 0))
            .sum()
            .alias("identical_first"),
            ((pl.col("basis") == "UNAMBIGUOUS_RESIDUAL") & (pl.col("side") == 0))
            .sum()
            .alias("unambiguous_residual"),
            (pl.col("outcome") == RecordOutcome.DUPLICATE_UNRESOLVED).sum().alias("unresolved"),
            (pl.col("outcome") == RecordOutcome.DUPLICATE_EXCLUDED).sum().alias("excluded"),
            pl.col("outcome")
            .is_in([RecordOutcome.SOURCE_ONLY, RecordOutcome.TARGET_ONLY])
            .sum()
            .alias("side_only"),
            *((pl.col("found").any().alias("found"),) if search else ()),
        )
        .filter((pl.col("source_occurrences") > 1) | (pl.col("target_occurrences") > 1))
    )
    if search:
        group = group.filter(pl.col("found")).drop("found")
    return (
        (group if include_key_columns else group.drop(key_names))
        .with_columns(_duplicate_status())
        .sort("source_ref", "target_ref", nulls_last=True)
    )


def duplicate_projection(
    result: ReconciliationResult, scope: ProjectionScope[DuplicateQuery], offset: int, limit: int
) -> ProjectionPage[DuplicateQuery, DuplicateRow]:
    check_scope(result, scope, offset, limit)
    if not result.plan.keys:
        raise ValueError("Reconciliation duplicate groups require keyed comparison.")
    groups = duplicate_relation(result, _term(scope.query.search))
    if scope.query.status is not None:
        groups = groups.filter(pl.col("status") == scope.query.status)

    def hydrate() -> Iterator[DuplicateRow]:
        for row in groups.slice(offset, limit).iter_rows(named=True):
            source, target = row.pop("source_ref"), row.pop("target_ref")
            ref = (
                DuplicateRef(Side.SOURCE, source)
                if source is not None
                else DuplicateRef(Side.TARGET, target)
            )
            positions = []
            for side, record in zip(_SIDES, (source, target), strict=True):
                positions.append(
                    None
                    if record is None
                    else ledger(result, side)
                    .filter(pl.col("record_id") == record)["original_position"]
                    .item()
                )
            yield DuplicateRow(
                ref,
                key_components(result, *positions),
                status=DuplicateStatus(row.pop("status")),
                **row,
            )

    return ProjectionPage(scope, bounded(hydrate(), groups.height).items, groups.height, offset)


def occurrence_relation(result: ReconciliationResult, query: OccurrenceQuery) -> pl.DataFrame:
    if result.keyless is None:
        raise ValueError("Occurrence groups are available in keyless mode.")
    search = _term(query.search)
    groups = result.keyless.groups.select(
        "group_id",
        "source_occurrences",
        "target_occurrences",
        "exact_matches",
        "rule_matches",
        pl.col("source_only").alias("source_surplus"),
        pl.col("target_only").alias("target_surplus"),
    )
    if query.view is OccurrenceView.RULES:
        groups = groups.filter(pl.col("rule_matches") > 0)
    elif query.view is OccurrenceView.EXACT:
        groups = groups.filter(pl.col("exact_matches") > 0)
    if search or query.side is not None or query.view is OccurrenceView.SURPLUS:
        members = []
        for side in _SIDES:
            if query.side is not None and query.side is not side:
                continue
            rows = ledger(result, side).filter(pl.col("group_id").is_not_null())
            if query.view is OccurrenceView.SURPLUS:
                rows = rows.filter(pl.col("outcome") == _unmatched(side))
            members.append(_find_originals(result, side, rows, search).select("group_id"))
        counts = pl.concat(members).group_by("group_id").len(name="matching_contributors")
        groups = groups.join(counts, on="group_id", how="inner")
    return groups.sort("group_id")


def occurrence_projection(
    result: ReconciliationResult, scope: ProjectionScope[OccurrenceQuery], offset: int, limit: int
) -> ProjectionPage[OccurrenceQuery, OccurrenceRow]:
    check_scope(result, scope, offset, limit)
    groups = occurrence_relation(result, scope.query)
    items = (
        OccurrenceRow(**row)
        for row in groups.slice(offset, limit)
        .with_columns(
            pl.col("matching_contributors")
            if "matching_contributors" in groups.columns
            else pl.lit(None).alias("matching_contributors")
        )
        .iter_rows(named=True)
    )
    return ProjectionPage(scope, bounded(items, groups.height).items, groups.height, offset)


def diagnostic_relations(
    result: ReconciliationResult, side: Side, query: DiagnosticQuery, search: str
) -> Iterator[tuple[pl.DataFrame, int]]:
    prepared = result.preparation.prepared[side_index(side)]
    candidates = ledger(result, side)
    if query.record_id is not None:
        candidates = candidates.filter(pl.col("record_id") == query.record_id)
    if query.outcome is not None:
        candidates = candidates.filter(pl.col("outcome") == query.outcome)
    positions = candidates["original_position"]
    found = None
    if search:
        ids = _search_ids(result, side, search)["record_id"]
        found = candidates["record_id"].is_in(ids.implode())

    # One bit per candidate and column; hydrate only the final page's distinct cells.
    masks = []
    for column, failures in error_masks(result, side):
        binding = ColumnBinding(prepared.version, column.internal_id, column.label, column.position)
        if query.column is not None and binding != query.column:
            continue
        mask = failures.gather(positions)
        if found is not None and search not in column.label.lower():
            mask &= found
        if mask.any():
            masks.append((column.position, mask))
    if not masks:
        return
    length = max(1, 16_384 // len(masks))
    for start in range(0, len(positions), length):
        chunk = positions.slice(start, length)
        affected = pl.repeat(False, len(chunk), dtype=pl.Boolean, eager=True)
        frames = []
        for column_position, errors in masks:
            mask = errors.slice(start, length)
            if mask.any():
                affected |= mask
                frames.append(
                    pl.DataFrame({"position": chunk.filter(mask)}).with_columns(
                        pl.lit(column_position, dtype=pl.UInt32).alias("column")
                    )
                )
        if frames:
            yield pl.concat(frames).sort("position", "column"), int(affected.sum())


def diagnostic_projection(
    result: ReconciliationResult, scope: ProjectionScope[DiagnosticQuery], offset: int, limit: int
) -> DiagnosticPage:
    check_scope(result, scope, offset, limit)
    query = scope.query
    search = _term(query.search)
    sides = _SIDES if query.side is None else (query.side,)
    bindings = {
        (side, column.position): ColumnBinding(
            dataset.identity.version, column.internal_id, column.label, column.position
        )
        for side in sides
        for dataset in (result.preparation.prepared[side_index(side)].dataset,)
        for column in dataset.columns
    }
    if query.column is not None and query.column not in bindings.values():
        raise ValueError("Select an affected column from the applicable dataset.")
    selected: list[tuple[Side, int, int]] = []
    total = affected = 0
    for side in sides:
        for rows, count in diagnostic_relations(result, side, query, search):
            start = max(0, offset - total)
            take = min(rows.height - start, limit - len(selected))
            if take > 0:
                selected.extend(
                    (side, pos, col) for pos, col in rows.slice(start, take).iter_rows()
                )
            total += rows.height
            affected += count
    mode = result.plan.assessment.basis.settings.mode

    def hydrate() -> Iterator[DiagnosticRow]:
        for side, position, column in selected:
            binding = bindings[side, column]
            value = operand(result, side, binding, position)
            row = ledger(result, side).row(position, named=True)
            disposition = row["disposition"]
            if row.get("pair_id") is not None and row["outcome"] == RecordOutcome.ERROR:
                disposition = "RETAINED_ERROR_PAIR"
            normalization = value.normalization
            roles = normalization.roles if normalization else ()
            conversion = normalization.conversion if normalization else None
            reason = (
                "The original cell contains an Excel error."
                if value.state is CellState.EXCEL_ERROR
                else (value.reason or "Conversion error").replace("_", " ").capitalize()
            )
            yield DiagnosticRow(
                reference_at(result, side, position),
                _side_keys(result, side, position),
                binding,
                preview(value),
                conversion.target if conversion else None,
                reason,
                value.reason,
                roles,
                tuple(
                    role for role in roles if is_primary_error(role, value.state, mode, disposition)
                ),
                RecordOutcome(row["outcome"]),
            )

    return DiagnosticPage(
        ProjectionPage(scope, bounded(hydrate(), total).items, total, offset), affected
    )
