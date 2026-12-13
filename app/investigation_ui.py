"""Streamlit bindings for the retained result investigation."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation, localcontext
from enum import StrEnum
from fractions import Fraction
from math import floor
from typing import Literal

import polars as pl
import streamlit as st

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome, RuleResult
from diffiq.domain.comparison_operands import ComparisonOperand, Domain, decode_semantic
from diffiq.domain.comparison_rules import MICROS_PER_DAY
from diffiq.domain.mapping import ColumnPair
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.sources import Side
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.investigation_evidence import (
    VALUE_WINDOW,
    FieldDetail,
    RecordDetail,
    RecordFields,
)
from diffiq.services.investigation_queries import (
    Category,
    Entry,
    EntryKind,
    GroupKind,
    GroupSelection,
    InvestigationQuery,
    ResultScope,
    SortBy,
)
from diffiq.services.reconciliation_results import (
    InvestigationIntent,
    InvestigationScope,
    RetainedResult,
)

_INTENTS = {
    InvestigationScope.COMPARISON: Category.ALL,
    InvestigationScope.EXACT: Category.EXACT,
    InvestigationScope.RULES: Category.RULES,
    InvestigationScope.MISMATCH: Category.MISMATCH,
    InvestigationScope.ERROR_PAIRS: Category.ERROR_PAIRS,
    InvestigationScope.SOURCE_ONLY: Category.SOURCE_ONLY,
    InvestigationScope.TARGET_ONLY: Category.TARGET_ONLY,
    InvestigationScope.QUALITY: Category.QUALITY,
    InvestigationScope.COLUMN: Category.COLUMN,
}
_PAIRED = {
    Category.ALL,
    Category.MISMATCH,
    Category.EXACT,
    Category.RULES,
    Category.ERROR_PAIRS,
    Category.COLUMN,
}
ValueView = Literal["Original", "Prepared", "Both"]


def _rate(value: int | Fraction | None) -> str:
    return f"{float(value):.2f}%" if value is not None else "N/A"


def _exact(value: Fraction | None) -> str:
    if value is None:
        return "N/A"
    denominator = value.denominator
    for factor in (2, 5):
        while denominator % factor == 0:
            denominator //= factor
    if denominator != 1:
        return str(value)
    with localcontext() as context:
        context.prec = len(str(abs(value.numerator))) + len(str(value.denominator)) * 4 + 2
        return format(Decimal(value.numerator) / Decimal(value.denominator), "f")


def _difference_bound(text: str) -> Fraction | None:
    if not text.strip():
        return None
    message = "Enter a finite decimal for the difference bound, with exponent between -400 and 400."
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise ValueError(message) from None
    exponent = value.as_tuple().exponent
    if not isinstance(exponent, int) or abs(exponent) > 400:
        raise ValueError(message)
    return Fraction(value)


def _label(mapping: ColumnPair) -> str:
    return f"{mapping.source.label} [{mapping.source.position}] ↔ {mapping.target.label} [{mapping.target.position}]"


def _signature_value(token: str) -> str:
    value = decode_semantic(token)
    if value is None or value.domain is Domain.NULL:
        return "Null"
    if not isinstance(value.value, Fraction):
        return str(value.value)
    if value.domain is Domain.DATE and 1 <= value.value <= datetime.max.toordinal():
        return datetime.fromordinal(int(value.value)).date().isoformat()
    if value.domain in (Domain.LOCAL, Domain.INSTANT):
        micros = floor(value.value)
        days, within_day = divmod(micros, MICROS_PER_DAY)
        if not 1 <= days <= datetime.max.toordinal():
            return _exact(value.value)
        parsed = datetime.fromordinal(days) + timedelta(microseconds=within_day)
        if value.domain is Domain.INSTANT:
            parsed = parsed.replace(tzinfo=UTC)
        remainder = value.value - micros
        return parsed.isoformat() + (f" + {_exact(remainder)} µs" if remainder else "")
    return _exact(value.value)


def _table(rows: list[dict[str, object]]) -> None:
    if rows:
        st.dataframe(pl.DataFrame(rows, infer_schema_length=None), hide_index=True)


def _enum_label(value: StrEnum | None) -> str:
    return "Any" if value is None else str(value).replace("_", " ").capitalize()


def _choose_page(key: str, total: int, limit: int) -> None:
    count = max(1, (total + limit - 1) // limit)
    st.number_input("Page", min_value=1, max_value=count, step=1, key=key)
    st.caption(f"{total:,} entries in this view · {count:,} page(s)")


def _offset(key: str, limit: int) -> int:
    return (int(st.session_state.get(key, 1)) - 1) * limit


def _values(operand: ComparisonOperand, view: ValueView, prefix: str = "") -> dict[str, object]:
    original = operand.original
    value = "Null" if original is None else str(original.value)
    prepared = (
        f"Unavailable ({operand.state})"
        if operand.failed
        else "Null"
        if operand.normalized is None
        else str(operand.prepared_value)
    )
    values: dict[str, object] = {}
    if view in ("Original", "Both"):
        values[f"{prefix}Original"] = value
    if view in ("Prepared", "Both"):
        values[f"{prefix}Prepared"] = prepared
    values[f"{prefix}State"] = _enum_label(operand.state)
    values[f"{prefix}Reason"] = operand.reason
    return values


def _normalization(operand: ComparisonOperand) -> str:
    rule = operand.normalization
    if rule is None:
        return "Original value"
    operations = rule.string.model_dump_json(exclude_defaults=True)
    if rule.conversion is not None:
        operations += f" · {rule.conversion.model_dump_json()}"
    return operations


def _cell_row(cell: RuleResult, view: ValueView, *, reference: str = "") -> dict[str, object]:
    delta = cell.signed_difference
    unit = cell.difference_unit or ("microseconds" if delta is not None else None)
    return {
        "Record or column": reference or f"{cell.source.column.label} ↔ {cell.target.column.label}",
        **_values(cell.source, view, "Source "),
        **_values(cell.target, view, "Target "),
        "Difference": "Yes"
        if cell.outcome in (Outcome.VALUE_MISMATCH, Outcome.NULL_MISMATCH)
        else "",
        "Cell outcome": _enum_label(cell.outcome),
        "Explanation": cell.explanation,
        "Signed difference": _exact(delta),
        "Absolute difference": _exact(abs(delta) if delta is not None else None),
        "Unit": unit,
        "Signed percentage": f"{_exact(cell.signed_percent)}%"
        if cell.signed_percent is not None
        else "N/A",
        "Rounded operands": " / ".join(map(str, cell.rounded)) if cell.rounded else None,
        "Comparison rules": cell.rules.model_dump_json(exclude_none=True),
        "Source normalization": _normalization(cell.source),
        "Target normalization": _normalization(cell.target),
        "Tolerance checks": ", ".join(
            f"{name}: {'met' if passed else 'failed'}" for name, passed in cell.checks
        ),
    }


def _field_row(field: FieldDetail, view: ValueView) -> dict[str, object]:
    operand = field.operand
    rule = operand.normalization
    expected = getattr(rule.conversion, "target", None) if rule else None
    return {
        "Column": f"{operand.column.label} [{operand.column.position}]",
        **_values(operand, view),
        "Worksheet cell": field.location.cell,
        "Expected type": expected,
        "Diagnostic": (
            "Determines outcome" if field.primary_error else "Secondary" if operand.failed else None
        ),
        "Normalization": _normalization(operand),
    }


def _entry_row(entry: Entry) -> dict[str, object]:
    if entry.kind is EntryKind.SIGNATURE:
        return {
            "Group": entry.reference + 1,
            "Source occurrences": entry.source_occurrences,
            "Target occurrences": entry.target_occurrences,
            "Exact matched": entry.exact_matches,
            "Rule matched": entry.rule_matches,
            "Total matched": (entry.exact_matches or 0) + (entry.rule_matches or 0),
            "Source surplus": entry.source_only,
            "Target surplus": entry.target_only,
            "Contributors matching filters": entry.matching_contributors,
        }
    return {
        "Unit": entry.kind.value,
        "Source original": entry.source_id,
        "Target original": entry.target_id,
        "Primary outcome": _enum_label(entry.outcome),
        "Mismatched columns": entry.mismatches,
        "Cell outcome": _enum_label(entry.cell_outcome) if entry.cell_outcome else None,
        "Signed numeric difference": _exact(entry.signed_difference)
        if entry.signed_difference is not None
        else None,
    }


def _original(
    setup: ComparisonSetup,
    result: RetainedResult,
    detail: RecordDetail,
    view: ValueView,
    key: str,
    *,
    default: RecordFields = RecordFields.ORIGINAL,
) -> None:
    ref = detail.reference
    loc = ref.location
    original = (
        f"{ref.worksheet}, worksheet row {loc.worksheet_row}"
        if loc.worksheet_row is not None
        else f"logical record {loc.record}, physical lines {loc.line_start}–{loc.line_end}"
    )
    st.text(f"{ref.side} · {ref.filename} · {original}")
    st.text(
        f"Original ID {ref.record_id} · ingested position {ref.ingested_row} · {_enum_label(detail.outcome)}"
    )
    st.caption(f"Dataset version {ref.dataset_version} · execution {ref.execution_id}")
    if detail.working_position is not None:
        st.caption(f"Working position {detail.working_position}")
    if detail.outcome is RecordOutcome.INVALID_KEY:
        st.info("At least one key component is null or a preserved Excel error.")
    elif detail.disposition in ("KEY_CONVERSION_ERROR", "SIGNATURE_CONVERSION_ERROR"):
        st.info(
            "Preparation could not construct a usable matching value. This original was excluded."
        )
    elif detail.outcome in (RecordOutcome.SOURCE_ONLY, RecordOutcome.TARGET_ONLY):
        if result.settings.mode is ComparisonMode.KEYLESS:
            st.info("This original contributes to the surplus of its occurrence group.")
        elif result.settings.mode is ComparisonMode.ROW_POSITION:
            st.info("The opposite prepared input ends before this working position.")
        else:
            st.info("No eligible opposite original remained to match this key.")
    if detail.diagnostic_count:
        st.caption(f"{detail.diagnostic_count} diagnostic occurrence(s) on this original.")
    fields = [RecordFields.ORIGINAL, RecordFields.ERRORS]
    if result.keys:
        fields.append(RecordFields.KEYS)
    config = (
        result.settings.duplicates.source
        if ref.side is Side.SOURCE
        else result.settings.duplicates.target
    )
    if config.enabled:
        fields.append(RecordFields.DEDUPLICATION)
    choice = st.selectbox(
        "Original details",
        fields,
        index=fields.index(default) if default in fields else 0,
        key=f"{key}_fields",
    )
    if choice is RecordFields.DEDUPLICATION:
        st.text(f"{config.basis} · {config.retention} · {_enum_label(config.tie)}")
        st.text(
            f"{_enum_label_text(detail.audit_reason)} · group {detail.audit_group} · retained original {detail.audit_survivor}"
        )
        for order in config.order:
            direction = "descending" if order.descending else "ascending"
            st.text(
                f"{order.column.label} · {direction} · nulls {'last' if order.nulls_last else 'first'}"
            )
    limit = st.selectbox("Fields per page", [1, 5, 10, 25], index=2, key=f"{key}_limit")
    page_key = f"{key}_{choice}_{limit}_fields_page"
    try:
        page = setup.inspect_original_fields(
            result.execution_id,
            ref.side,
            ref.record_id,
            choice,
            offset=_offset(page_key, limit),
            limit=limit,
        )
        _table(
            [
                _field_row(
                    field,
                    "Both" if choice in (RecordFields.KEYS, RecordFields.DEDUPLICATION) else view,
                )
                for field in page.items
            ]
        )
        _choose_page(page_key, page.total, limit)
    except ValueError as error:
        st.warning(str(error))
    with st.expander("Inspect a long value", key=f"{key}_long", on_change="rerun") as expanded:
        if expanded.open:
            dataset = result.source if ref.side is Side.SOURCE else result.target
            columns = {
                column.internal_id: f"{column.label} [{column.position}]"
                for column in dataset.columns
            }
            column_id = st.selectbox(
                "Original column",
                list(columns),
                format_func=columns.__getitem__,
                key=f"{key}_long_column",
            )
            prepared = st.checkbox("Prepared value", key=f"{key}_long_prepared")
            value_key = f"{key}_{column_id}_{prepared}_long_page"
            window = setup.inspect_value_window(
                result.execution_id,
                ref.side,
                ref.record_id,
                column_id,
                prepared_value=prepared,
                offset=_offset(value_key, VALUE_WINDOW),
            )
            st.text(window.text if window.text is not None else _enum_label(window.state))
            _choose_page(value_key, window.characters, VALUE_WINDOW)


def _enum_label_text(value: str) -> str:
    return value.replace("_", " ").capitalize()


def _contributors(
    setup: ComparisonSetup, result: RetainedResult, group: GroupSelection, view: ValueView, key: str
) -> None:
    for side in (Side.SOURCE, Side.TARGET):
        if group.kind is GroupKind.DEDUPLICATION and group.side is not side:
            continue
        limit = 10
        page_key = f"{key}_{side}_contributors"
        scope = ResultScope(
            result.execution_id, InvestigationQuery(Category.ORIGINALS, side=side, group=group)
        )
        page = setup.investigate(scope, offset=_offset(page_key, limit), limit=limit)
        st.text(f"{side} contributors · {page.total:,}")
        _table([_entry_row(row) for row in page.entries])
        _choose_page(page_key, page.total, limit)
        refs = [row.reference for row in page.entries]
        selected = st.selectbox(
            f"Inspect {side} contributor",
            refs,
            index=None,
            key=f"{page_key}_{_offset(page_key, limit)}_inspect",
        )
        if selected is not None:
            detail = setup.inspect_original(result.execution_id, side, selected)
            _original(
                setup,
                result,
                detail,
                view,
                f"{page_key}_{selected}",
                default=(
                    RecordFields.DEDUPLICATION
                    if group.kind is GroupKind.DEDUPLICATION
                    else RecordFields.ORIGINAL
                ),
            )


def _inspect(
    setup: ComparisonSetup,
    result: RetainedResult,
    entry: Entry,
    view: ValueView,
    key: str,
    category: Category,
) -> None:
    execution = result.execution_id
    if entry.kind is EntryKind.SIGNATURE:
        st.caption("Selected normalized combination and attributed occurrences")
        limit = st.selectbox(
            "Signature columns per page", [1, 5, 10, 25], index=2, key=f"{key}_limit"
        )
        page_key = f"{key}_{limit}_signature_page"
        try:
            fields = setup.inspect_signature(
                execution, entry.reference, offset=_offset(page_key, limit), limit=limit
            )
            _table(
                [
                    {
                        "Comparison column": _label(mapping),
                        "Signature value": _signature_value(token),
                    }
                    for mapping, token in fields.items
                ]
            )
            _choose_page(page_key, fields.total, limit)
        except ValueError as error:
            st.warning(str(error))
            mappings = tuple(mapping for mapping, _ in result.rules)
            column = st.selectbox(
                "Long signature column",
                range(len(mappings)),
                format_func=lambda index: _label(mappings[index]),
                key=f"{key}_signature_column",
            )
            value_key = f"{key}_{column}_signature_window"
            chunk, characters = setup.inspect_signature_window(
                execution, entry.reference, column, offset=_offset(value_key, VALUE_WINDOW)
            )
            st.text(chunk)
            _choose_page(value_key, characters, VALUE_WINDOW)
        _contributors(
            setup, result, GroupSelection(GroupKind.SIGNATURE, entry.reference), view, key
        )
        return
    if entry.kind is EntryKind.PAIR:
        paired = setup.inspect_pair(execution, entry.reference)
        st.text(
            f"{_enum_label(paired.outcome)} · {_enum_label_text(paired.basis)} · {paired.mismatches} mismatched columns"
        )
        for original in (paired.source, paired.target):
            with st.expander(
                f"{original.reference.side} original",
                key=f"{key}_{original.reference.side}_open",
                on_change="rerun",
            ) as panel:
                if panel.open:
                    _original(setup, result, original, view, f"{key}_{original.reference.side}")
        mismatch = st.checkbox("Mismatched columns only", key=f"{key}_mismatched_cells")
        limit = st.selectbox("Cells per page", [1, 5, 10, 25], index=2, key=f"{key}_cell_limit")
        page_key = f"{key}_{limit}_{mismatch}_cells_page"
        cells = setup.inspect_pair_cells(
            execution,
            entry.reference,
            mismatched_only=mismatch,
            offset=_offset(page_key, limit),
            limit=limit,
        )
        _table([_cell_row(cell, view) for cell in cells.items])
        _choose_page(page_key, cells.total, limit)
        return
    side = Side.SOURCE if entry.source_id is not None else Side.TARGET
    detail = setup.inspect_original(execution, side, entry.reference)
    default = RecordFields.ORIGINAL
    if category is Category.ERRORS:
        default = RecordFields.ERRORS
    elif category is Category.DEDUPLICATION:
        default = RecordFields.DEDUPLICATION
    elif detail.outcome in {
        RecordOutcome.INVALID_KEY,
        RecordOutcome.DUPLICATE_EXCLUDED,
        RecordOutcome.DUPLICATE_UNRESOLVED,
    }:
        default = RecordFields.KEYS
    _original(setup, result, detail, view, key, default=default)
    if detail.outcome in {RecordOutcome.DUPLICATE_EXCLUDED, RecordOutcome.DUPLICATE_UNRESOLVED}:
        policy = result.settings.duplicates.residual
        reason = (
            "The duplicated key was excluded."
            if detail.outcome is RecordOutcome.DUPLICATE_EXCLUDED
            else "Identical-first processing left ambiguous originals."
        )
        st.text(f"{policy} · {reason}")
        _contributors(
            setup, result, GroupSelection(GroupKind.DUPLICATE, entry.reference, side), view, key
        )
    if detail.audit_group is not None and category is Category.DEDUPLICATION:
        _contributors(
            setup,
            result,
            GroupSelection(GroupKind.DEDUPLICATION, detail.audit_group, side),
            view,
            key,
        )


def _query(
    result: RetainedResult, category: Category, prefix: str, intent: InvestigationIntent | None
) -> InvestigationQuery:
    paired = result.summary.columns is not None and category in _PAIRED
    mappings = [mapping for mapping, _ in result.rules]
    search = st.text_input(
        "Search by original row or record reference" + (" or key" if result.keys else ""),
        max_chars=256,
        key=f"{prefix}_search",
    )
    side = st.selectbox(
        "Dataset side", [None, *Side], format_func=_enum_label, key=f"{prefix}_side"
    )
    outcomes = list(RecordOutcome)
    if result.settings.mode is ComparisonMode.KEYLESS:
        outcomes = [
            outcome
            for outcome in outcomes
            if outcome
            not in {
                RecordOutcome.MISMATCH,
                RecordOutcome.INVALID_KEY,
                RecordOutcome.DUPLICATE_EXCLUDED,
                RecordOutcome.DUPLICATE_UNRESOLVED,
            }
        ]
    elif not result.keys:
        outcomes = [
            outcome
            for outcome in outcomes
            if outcome
            not in {
                RecordOutcome.INVALID_KEY,
                RecordOutcome.DUPLICATE_EXCLUDED,
                RecordOutcome.DUPLICATE_UNRESOLVED,
            }
        ]
    outcome = st.selectbox(
        "Record outcome", [None, *outcomes], format_func=_enum_label, key=f"{prefix}_outcome"
    )
    options = [SortBy.REFERENCE]
    if result.keys:
        options.append(SortBy.KEY)
    mapping = cell_outcome = min_count = max_count = low = high = None
    mismatched = False
    if paired and mappings:
        options.append(SortBy.MISMATCHES)
        choices: list[ColumnPair | None] = (
            list(mappings) if category is Category.COLUMN else [None, *mappings]
        )
        selected = intent.column if intent and intent.column in mappings else None
        mapping = st.selectbox(
            "Comparison column",
            choices,
            index=choices.index(selected) if selected in choices else 0,
            format_func=lambda item: _label(item) if item is not None else "Any",
            key=f"{prefix}_column",
        )
        if mapping is not None:
            options.append(SortBy.MAGNITUDE)
            cell_outcome = st.selectbox(
                "Cell outcome",
                [None, *Outcome],
                format_func=_enum_label,
                key=f"{prefix}_cell_outcome",
            )
            mismatched = st.checkbox(
                "Require a mismatch on this column",
                value=bool(intent and intent.scope is InvestigationScope.COLUMN),
                key=f"{prefix}_column_mismatch",
            )
            minimum = st.text_input(
                "Minimum signed numeric difference", max_chars=80, key=f"{prefix}_numeric_min"
            )
            maximum = st.text_input(
                "Maximum signed numeric difference", max_chars=80, key=f"{prefix}_numeric_max"
            )
            low = _difference_bound(minimum)
            high = _difference_bound(maximum)
        min_count = st.number_input(
            "Minimum mismatched columns", min_value=0, step=1, value=None, key=f"{prefix}_min_count"
        )
        max_count = st.number_input(
            "Maximum mismatched columns", min_value=0, step=1, value=None, key=f"{prefix}_max_count"
        )
    sort = st.selectbox("Sort by", options, key=f"{prefix}_sort")
    descending = sort is not SortBy.REFERENCE and st.checkbox(
        "Descending", key=f"{prefix}_descending"
    )
    return InvestigationQuery(
        category,
        side,
        search,
        outcome,
        mapping,
        cell_outcome,
        mismatched,
        min_count,
        max_count,
        low,
        high,
        sort,
        descending,
    )


def show_investigation(setup: ComparisonSetup, result: RetainedResult) -> None:
    st.header("Mismatch analysis", anchor="mismatch-analysis")
    if not result.current:
        st.warning(
            "Previous result · inputs or settings changed. Investigation uses the pinned execution."
        )
    st.caption(
        f"Execution {result.execution_id} · overall match rate {_rate(result.summary.records.overall_rate.value)} · acceptance {result.summary.acceptance.verdict}"
    )
    keyless = result.settings.mode is ComparisonMode.KEYLESS
    categories = [
        Category.UNMATCHED if keyless else Category.MISMATCH,
        Category.ALL,
        Category.ORIGINALS,
        Category.EXACT,
        Category.RULES,
        Category.SOURCE_ONLY,
        Category.TARGET_ONLY,
        Category.ERRORS,
        Category.QUALITY,
        Category.DEDUPLICATION,
    ]
    if not keyless:
        categories += [Category.COLUMN, Category.ERROR_PAIRS]
    if result.keys:
        categories.extend(
            [Category.INVALID_KEY, Category.DUPLICATE_EXCLUDED, Category.DUPLICATE_UNRESOLVED]
        )
    intent: InvestigationIntent | None = st.session_state.get("result_investigation_intent")
    if intent is not None and intent.execution_id != result.execution_id:
        intent = None
    index = categories.index(_INTENTS[intent.scope]) if intent else 0
    seed_key = f"investigation_{result.execution_id}"
    if st.session_state.get("investigation_active_id") != result.execution_id:
        st.session_state["investigation_active_id"] = result.execution_id
        st.session_state.pop("investigation_query", None)
    remembered = st.session_state.get("investigation_navigation")
    if remembered != (result.execution_id, intent):
        st.session_state["investigation_navigation"] = (result.execution_id, intent)
        st.session_state["investigation_generation"] = (
            st.session_state.get("investigation_generation", 0) + 1
        )
    key = f"{seed_key}_{st.session_state.get('investigation_generation', 0)}"
    category = st.selectbox(
        "Investigation category", categories, index=index, key=f"{key}_category"
    )
    view: ValueView = st.radio(
        "Values", ["Original", "Prepared", "Both"], horizontal=True, key=f"{key}_values"
    )
    try:
        with st.expander("Filters and sorting"):
            query = _query(
                result,
                category,
                f"{key}_{category}",
                intent if category is categories[index] else None,
            )
        limit = st.selectbox("Entries per page", [10, 25, 50, 100], index=1, key=f"{key}_size")
        if st.session_state.get("investigation_query") != (query, limit):
            st.session_state["investigation_query"] = (query, limit)
            st.session_state["investigation_page_generation"] = (
                st.session_state.get("investigation_page_generation", 0) + 1
            )
        page_key = f"{key}_{st.session_state['investigation_page_generation']}_page"
        page = setup.investigate(
            ResultScope(result.execution_id, query), offset=_offset(page_key, limit), limit=limit
        )
        if not page.entries:
            st.info("No entries match this scope.")
        _table([_entry_row(entry) for entry in page.entries])
        _choose_page(page_key, page.total, limit)
    except ValueError as error:
        st.warning(str(error))
        return
    if category is Category.COLUMN and query.column is not None:
        stats = next(col for col in result.summary.columns or () if col.mapping == query.column)
        st.text(
            f"{stats.evaluated:,} evaluated · match {_rate(stats.match_rate.value)} · mismatch {_rate(stats.mismatch_rate.value)} · conversion error {_rate(stats.error_rate.value)}"
        )
        try:
            cells = setup.inspect_column(
                result.execution_id, query.column, tuple(item.reference for item in page.entries)
            )
            _table(
                [
                    _cell_row(cell, view, reference=f"{entry.source_id} ↔ {entry.target_id}")
                    for entry, cell in zip(page.entries, cells.items, strict=True)
                ]
            )
        except ValueError as error:
            st.warning(str(error))
    if category is Category.ERRORS:
        for side, quality in (
            (Side.SOURCE, result.summary.source_quality),
            (Side.TARGET, result.summary.target_quality),
        ):
            st.text(
                f"{side} · {quality.active_error_cells:,} active diagnostic occurrences on {quality.active_error_records:,} originals · {quality.excel_error_cells:,} typed Excel errors on {quality.excel_error_records:,} originals"
            )
    labels = [
        f"Group {entry.reference + 1}"
        if entry.kind is EntryKind.SIGNATURE
        else f"Source {entry.source_id} ↔ Target {entry.target_id}"
        if entry.kind is EntryKind.PAIR
        else f"Source {entry.source_id}"
        if entry.source_id is not None
        else f"Target {entry.target_id}"
        for entry in page.entries
    ]
    selected = st.selectbox(
        "Inspect entry",
        range(len(labels)),
        index=None,
        format_func=labels.__getitem__,
        key=f"{page_key}_{_offset(page_key, limit)}_detail",
    )
    if selected is not None:
        try:
            _inspect(
                setup,
                result,
                page.entries[selected],
                view,
                f"{page_key}_{_offset(page_key, limit)}_{selected}",
                category,
            )
        except ValueError as error:
            st.warning(str(error))
