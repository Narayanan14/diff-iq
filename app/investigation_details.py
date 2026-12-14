"""On-demand original, comparison and occurrence inspection."""

from collections.abc import Callable
from uuid import UUID

import streamlit as st
from investigation_controls import (
    CELL_LABELS,
    RECORD_LABELS,
    Controls,
    TableRow,
    ValueView,
    comparand_row,
    exact,
    field_label,
    keys_row,
    locator,
    offset,
    pager,
    readable,
    signature_value,
    table,
    table_key,
    values,
)

from diffiq.domain.comparison_evaluation import Outcome, RuleResult
from diffiq.domain.mapping import ColumnBinding, ColumnPair
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.sources import Side
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.investigation_evidence import VALUE_WINDOW, RecordFields, RecordRef
from diffiq.services.investigation_pairs import PairRow
from diffiq.services.reconciliation_results import RetainedResult

type MappingLabel = Callable[[ColumnPair], str]


def original_value(
    setup: ComparisonSetup, ref: RecordRef, bindings: tuple[ColumnBinding, ...], controls: Controls
) -> None:
    with st.expander("Inspect a long value", key=controls.key("long"), on_change="rerun") as panel:
        if panel.open:
            binding = st.selectbox(
                "Value column", bindings, format_func=field_label, key=controls.key("long-column")
            )
            prepared = st.checkbox("Prepared value", key=controls.key("long-prepared"))
            scope = controls.child(f"window-{binding.internal_id}-{prepared}")
            window = setup.inspect_value_window(
                ref.execution_id,
                ref.side,
                ref.record_id,
                binding.internal_id,
                prepared_value=prepared,
                offset=offset(scope, VALUE_WINDOW),
            )
            if window.text is not None:
                st.text(window.text)
                st.caption(f"{window.characters:,} characters")
                pager(scope, window.characters, VALUE_WINDOW)
            else:
                st.info(readable(window.state))


def _bindings(result: RetainedResult, side: Side) -> tuple[ColumnBinding, ...]:
    item = result.source if side is Side.SOURCE else result.target
    return tuple(
        ColumnBinding(item.version, column.internal_id, column.label, column.position)
        for column in item.columns
    )


def inspect_original(
    setup: ComparisonSetup,
    result: RetainedResult,
    ref: RecordRef,
    view: ValueView,
    controls: Controls,
    *,
    default: RecordFields = RecordFields.ORIGINAL,
    visibility: Controls | None = None,
) -> None:
    detail = setup.inspect_original(ref.execution_id, ref.side, ref.record_id)
    st.markdown("**Selected original**")
    st.text(f"{ref.side} row {locator(ref)} · {RECORD_LABELS[detail.outcome]}")
    if detail.working_position is not None:
        st.caption(f"Working position {detail.working_position:,}")
    choices = [RecordFields.ORIGINAL]
    config = result.settings.duplicates.for_side(ref.side).effective
    if default is RecordFields.DEDUPLICATION or config.enabled:
        choices.append(RecordFields.DEDUPLICATION)
    if detail.diagnostic_count:
        choices.append(RecordFields.ERRORS)
    if result.keys:
        choices.append(RecordFields.KEYS)
    fields = st.selectbox(
        "Original details", choices, index=choices.index(default), key=controls.key("fields")
    )
    bindings = _bindings(result, ref.side)
    visible = None
    if visibility is not None and fields is RecordFields.ORIGINAL:
        selected = st.multiselect(
            "Visible columns",
            bindings,
            format_func=field_label,
            placeholder="All columns",
            **visibility.input("columns", []),
        )
        if selected:
            visible = tuple(selected)
    if fields is RecordFields.DEDUPLICATION:
        st.text(f"{config.basis} · {config.retention}")
        st.text(readable(detail.audit_reason))
        if detail.audit_survivor is not None:
            st.text(f"Retained original reference {detail.audit_survivor}")
        for order in config.order:
            direction = "descending" if order.descending else "ascending"
            nulls = "last" if order.nulls_last else "first"
            st.text(f"{field_label(order.column)} · {direction} · nulls {nulls}")
        if config.order:
            st.text(f"Ordering ties · {config.tie}")
    limit = st.selectbox(
        "Fields per page", (1, 5, 10, 25), index=2, key=controls.key("field-limit")
    )
    scope = controls.child(
        f"fields-{fields.name}-{limit}-{tuple(b.internal_id for b in visible or ())}"
    )
    try:
        page = setup.inspect_original_fields(
            ref.execution_id,
            ref.side,
            ref.record_id,
            fields,
            offset=offset(scope, limit),
            limit=limit,
            visible_columns=visible,
        )
        field_view = "Both" if fields in (RecordFields.KEYS, RecordFields.DEDUPLICATION) else view
        rows: list[TableRow] = []
        for item in page.items:
            row = {
                "Column": field_label(item.operand.column),
                **values(item.operand, field_view, "Value"),
            }
            if fields is RecordFields.ERRORS:
                row["Reason"] = readable(item.operand.reason or item.operand.state)
                row["Diagnostic role"] = "Determines outcome" if item.primary_error else "Secondary"
                if item.location.cell:
                    row["Worksheet cell"] = item.location.cell
            rows.append(row)
        table(rows)
        if page.total > limit:
            pager(scope, page.total, limit)
    except ValueError as error:
        st.warning(str(error))
    if bindings:
        original_value(setup, ref, bindings, controls)
    with st.expander(
        "Original provenance", key=controls.key("provenance"), on_change="rerun"
    ) as panel:
        if panel.open:
            st.text(f"File {ref.filename}")
            loc = ref.location
            if ref.worksheet:
                st.text(f"Worksheet {ref.worksheet} · row {loc.worksheet_row}")
            elif loc.line_start is not None:
                st.text(
                    f"Logical record {loc.record} · physical lines {loc.line_start}–{loc.line_end}"
                )
            st.text(f"Original ID {ref.record_id} · ingested position {ref.ingested_row}")
            st.text(f"Dataset version {ref.dataset_version} · execution {ref.execution_id}")
            st.text(f"Preparation disposition · {readable(detail.disposition)}")
            if detail.pair_id is not None:
                st.text(f"Established pair reference {detail.pair_id}")
                pair = setup.inspect_pair(ref.execution_id, detail.pair_id)
                opposite = (
                    pair.target.reference if ref.side is Side.SOURCE else pair.source.reference
                )
                st.text(f"{opposite.side} counterpart · row {locator(opposite)}")
                st.text(f"Pairing basis · {readable(pair.basis)}")
            if detail.group_id is not None:
                st.text(f"Occurrence group {detail.group_id + 1}")
            if detail.audit_group is not None:
                st.text(
                    f"Deduplication group {detail.audit_group} · {readable(detail.audit_reason)}"
                )
            if detail.diagnostic_count:
                st.text(f"{detail.diagnostic_count:,} diagnostic occurrences on this original")


def show_comparison(cell: RuleResult) -> None:
    st.text(cell.explanation)
    if cell.signed_difference is not None:
        st.text(
            f"Signed difference {exact(cell.signed_difference)}"
            + (f" {cell.difference_unit}" if cell.difference_unit else "")
        )
        st.text(f"Absolute difference {exact(abs(cell.signed_difference))}")
    if cell.signed_percent is not None:
        st.text(f"Signed percentage {exact(cell.signed_percent)}%")
    if cell.rounded:
        st.text(f"Rounded operands {cell.rounded[0]} / {cell.rounded[1]}")
    for name, passed in cell.checks:
        st.text(f"{name} · {'met' if passed else 'failed'}")
    st.json(cell.rules.model_dump(mode="json", exclude_none=True), expanded=False)
    for side, value in (("Source", cell.source), ("Target", cell.target)):
        if value.reason:
            st.text(f"{side} · {readable(value.reason)}")
        if value.normalization:
            applied = value.normalization
            st.json(
                {
                    "side": side,
                    "preparation": applied.string.model_dump(mode="json", exclude_defaults=True),
                    "conversion": applied.conversion.model_dump(mode="json")
                    if applied.conversion
                    else None,
                },
                expanded=False,
            )


def inspect_cell(
    setup: ComparisonSetup,
    mapping: ColumnPair,
    pair_id: int,
    source: RecordRef,
    target: RecordRef,
    controls: Controls,
) -> None:
    st.text(f"Selected cell · Source row {locator(source)} · Target row {locator(target)}")
    with st.expander(
        "Comparison evidence", key=controls.key("evidence"), on_change="rerun"
    ) as panel:
        if panel.open:
            try:
                (cell,) = setup.inspect_column(source.execution_id, mapping, (pair_id,)).items
                show_comparison(cell)
            except ValueError as error:
                st.warning(str(error))
            for ref, column in ((source, mapping.source), (target, mapping.target)):
                st.markdown(f"**{ref.side} value**")
                original_value(setup, ref, (column,), controls.child(ref.side.name))


def inspect_pair(
    setup: ComparisonSetup,
    result: RetainedResult,
    row: PairRow,
    view: ValueView,
    controls: Controls,
    mapping_label: MappingLabel,
) -> None:
    pair = row.pair
    st.markdown("**Selected pair**")
    st.text(f"Source row {locator(pair.source)} · Target row {locator(pair.target)}")
    if pair.comparison_position is not None:
        st.text(f"Working comparison position {pair.comparison_position:,}")
    if pair.keys:
        table([keys_row(pair.keys, "Both")])
    st.caption(
        f"{RECORD_LABELS[row.outcome]} · {row.compared:,} compared · {row.matched:,} matched"
        f" · {row.mismatches:,} mismatched columns · {row.error_cells:,} conversion errors"
    )
    choices = ("Mismatched columns", "All columns", "Rule-based matches", "Conversion errors")
    default = 0 if row.mismatches else 3 if row.outcome is RecordOutcome.ERROR else 1
    focus = st.selectbox("Comparison details", choices, index=default, key=controls.key("focus"))
    limit = st.selectbox("Cells per page", (1, 5, 10, 25), index=2, key=controls.key("limit"))
    page_controls = controls.child(f"cells-{focus}-{limit}")
    try:
        page = setup.inspect_pair_cells(
            result.execution_id,
            row.pair_id,
            offset=offset(page_controls, limit),
            limit=limit,
            mismatched_only=focus == "Mismatched columns",
            rule_matches_only=focus == "Rule-based matches",
            outcomes=(Outcome.ERROR,) if focus == "Conversion errors" else (),
        )
        by_operands = {(mapping.source, mapping.target): mapping for mapping, _ in result.rules}
        mappings = tuple(
            by_operands[(cell.source.column, cell.target.column)] for cell in page.items
        )
        chosen = table(
            [
                {
                    "Comparison column": mapping_label(mapping),
                    **comparand_row(cell.source, cell.target, view),
                    "Outcome": CELL_LABELS[cell.outcome],
                }
                for cell, mapping in zip(page.items, mappings, strict=True)
            ],
            key=table_key(page_controls, focus, offset(page_controls, limit), limit, mappings),
            select=True,
        )
        if not page.items:
            st.info("No compared cells match this detail view.")
        if page.total > limit:
            pager(page_controls, page.total, limit)
        if chosen is not None:
            inspect_cell(
                setup,
                mappings[chosen],
                row.pair_id,
                pair.source,
                pair.target,
                controls.child(f"cell-{mappings[chosen].source.internal_id}"),
            )
    except ValueError as error:
        st.warning(str(error))
    for ref in (pair.source, pair.target):
        with st.expander(
            f"{ref.side} original", key=controls.key(ref.side.name), on_change="rerun"
        ) as panel:
            if panel.open:
                inspect_original(setup, result, ref, view, controls.child(ref.side.name))


def show_signature(
    setup: ComparisonSetup,
    execution: UUID,
    group_id: int,
    mappings: tuple[ColumnPair, ...],
    controls: Controls,
    mapping_label: MappingLabel,
) -> None:
    st.markdown("**Prepared occurrence signature**")
    limit = st.selectbox(
        "Signature columns per page", (1, 5, 10, 25), index=2, key=controls.key("limit")
    )
    scope = controls.child(f"signature-{limit}")
    try:
        page = setup.inspect_signature(
            execution, group_id, offset=offset(scope, limit), limit=limit
        )
        table(
            [
                {
                    "Comparison column": mapping_label(mapping),
                    "Prepared value": signature_value(token),
                }
                for mapping, token in page.items
            ]
        )
        if page.total > limit:
            pager(scope, page.total, limit)
    except ValueError as error:
        st.warning(str(error))
        index = st.selectbox(
            "Long signature column",
            range(len(mappings)),
            format_func=lambda i: mapping_label(mappings[i]),
            key=controls.key("column"),
        )
        window = controls.child(f"signature-window-{index}")
        chunk, total = setup.inspect_signature_window(
            execution, group_id, index, offset=offset(window, VALUE_WINDOW)
        )
        st.text(chunk)
        pager(window, total, VALUE_WINDOW)
