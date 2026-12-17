"""Investigation of the pinned reconciliation result."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import cast

import streamlit as st
from export_filters import difference_bound
from investigation_controls import (
    CELL_LABELS,
    PREFERENCES,
    RECORD_LABELS,
    Controls,
    TableRow,
    ValueView,
    comparand_row,
    field_label,
    keys_row,
    label,
    list_page,
    locator,
    offset,
    pager,
    preferences,
    readable,
    table,
    table_key,
    values,
)
from investigation_details import inspect_cell, inspect_original, inspect_pair, show_signature
from metric_format import format_percentage
from results_dashboard import show_execution_overview
from workflow_navigation import export_shortcut

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.mapping import ColumnPair
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.sources import Side
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.export_settings import (
    ExportIntent,
    ExportSettings,
    ReportFormat,
    ReportSection,
    ReportType,
    Scope,
    SectionQuery,
    Values,
)
from diffiq.services.investigation_evidence import RecordFields
from diffiq.services.investigation_originals import (
    DiagnosticQuery,
    DiagnosticRow,
    DuplicateQuery,
    DuplicateStatus,
    OccurrenceQuery,
    OccurrenceView,
    OriginalQuery,
    OriginalRow,
    OriginalView,
)
from diffiq.services.investigation_pairs import (
    CellRow,
    PairQuery,
    PairRow,
    PairView,
    ProjectionPage,
    ProjectionScope,
)
from diffiq.services.reconciliation_results import (
    InvestigationIntent,
    InvestigationScope,
    RetainedResult,
)

COLUMN = "Column Analysis"
RECORD = "Record Analysis"
GROUP = "Group Analysis"
UNMATCHED = "Unmatched Records"
QUALITY = "Data Quality"
AUDIT = "Audit & Traceability"
SOURCE_ONLY = "Source Only"
TARGET_ONLY = "Target Only"
ALL_UNMATCHED = "All Unmatched"
INVALID = "Invalid Keys"
DUPLICATES = "Duplicate Issues"
CONVERSIONS = "Conversion Errors"
DEDUP = "Deduplication Audit"
RULES = "Rule-Based Matches"
TRACE = "Record Traceability"
EXECUTION = "Execution Details"
OUTCOMES = {
    "Mismatched records": RecordOutcome.MISMATCH,
    "All paired records": None,
    "Exact matches": RecordOutcome.EXACT,
    "Matches with rules": RecordOutcome.RULES,
    "Retained conversion-error pairs": RecordOutcome.ERROR,
}


@dataclass(frozen=True)
class Investigation:
    setup: ComparisonSetup
    result: RetainedResult
    labels: dict[ColumnPair, str]

    @property
    def keyed(self) -> bool:
        return bool(self.result.keys)

    @property
    def keyless(self) -> bool:
        return self.result.settings.mode is ComparisonMode.KEYLESS

    def scope[Q](self, query: Q) -> ProjectionScope[Q]:
        return ProjectionScope(self.result.execution_id, query)

    def mapping(self, pair: ColumnPair) -> str:
        return self.labels[pair]


def _pick[Q, T](
    page: ProjectionPage[Q, T],
    limit: int,
    controls: Controls,
    display: Callable[[T], TableRow],
    identity: Callable[[T], object],
) -> T | None:
    if not page.items:
        return None
    st.caption("Select a row to inspect its evidence.")
    chosen = table(
        [display(item) for item in page.items],
        key=table_key(controls, page.scope, page.offset, limit, tuple(map(identity, page.items))),
        select=True,
    )
    return page.items[chosen] if chosen is not None else None


def _summary(inv: Investigation, controls: Controls) -> None:
    st.subheader("Full-column statistics")
    columns = inv.result.summary.columns or ()
    all_columns = st.checkbox("Show all comparison columns", **controls.input("all", False))
    visible = columns if all_columns else tuple(item for item in columns if item.mismatches)
    if not visible:
        st.info(
            "No comparison columns have ordinary mismatches. Show all columns to see the full statistics."
        )
        return
    scope = controls.child("summary-all" if all_columns else "summary-mismatches")
    if len(visible) > 25:
        st.caption(f"{len(visible):,} comparison columns")
        pager(scope, len(visible), 25, key="summary-page")
    start = offset(scope, 25, key="summary-page")
    table(
        [
            {
                "Comparison column": inv.mapping(item.mapping),
                "Compared": item.evaluated,
                "Matched": item.matches,
                "Mismatched": item.mismatches,
                "Match %": format_percentage(item.match_rate.value),
                "Mismatch %": format_percentage(item.mismatch_rate.value),
                **({"Conversion errors": item.errors} if any(c.errors for c in visible) else {}),
            }
            for item in visible[start : start + 25]
        ]
    )


def _export(
    inv: Investigation,
    controls: Controls,
    name: str,
    view: ValueView,
    *filters: tuple[ReportSection, SectionQuery],
) -> None:
    intent = ExportIntent(
        inv.result.execution_id,
        ExportSettings(
            ReportType.CUSTOM,
            ReportFormat.EXCEL,
            frozenset({ReportSection.EXECUTION, *(section for section, _ in filters)}),
            Scope.FILTERED,
            filters,
            Values(view.lower()),
        ),
    )
    export_shortcut(name, controls.key("export"), intent)


def _cell_filters(inv: Investigation, controls: Controls, view: PairView) -> PairQuery:
    mappings = tuple(
        st.multiselect(
            "Comparison columns",
            tuple(inv.labels),
            format_func=inv.mapping,
            placeholder="All comparison columns",
            **controls.input("mappings", []),
        )
    )
    search = controls.search(inv.keyed)
    sort, descending = controls.order(keyed=inv.keyed, numeric=len(mappings) == 1)
    low = high = None
    if len(mappings) == 1 and view is PairView.MISMATCHES:
        with st.expander(
            "Numeric difference filter", key=controls.key("numeric"), on_change="rerun"
        ) as panel:
            if panel.open:
                st.caption("These bounds use the signed target-minus-source difference.")
                st.text_input("Minimum difference", max_chars=64, **controls.input("minimum", ""))
                st.text_input("Maximum difference", max_chars=64, **controls.input("maximum", ""))
        for name in ("minimum", "maximum"):
            # The bounds stay in force while the controls are collapsed.
            value = difference_bound(str(preferences().get(controls.key(name), "")))
            if name == "minimum":
                low = value
            else:
                high = value
        if low is not None or high is not None:
            st.caption(
                f"Active numeric bounds · {low if low is not None else 'unbounded'} to {high if high is not None else 'unbounded'}"
            )
    return PairQuery(
        view,
        mappings,
        search,
        min_difference=low,
        max_difference=high,
        sort=sort,
        descending=descending,
    )


def _cells(inv: Investigation, controls: Controls, *, rules: bool = False) -> None:
    st.subheader("Rule-based cell matches" if rules else "Consolidated mismatch details")
    query = _cell_filters(inv, controls, PairView.RULES if rules else PairView.MISMATCHES)
    view = controls.values()
    _export(
        inv,
        controls,
        "Export rule-based matches" if rules else "Export mismatched cells",
        view,
        (ReportSection.RULE_MATCHES if rules else ReportSection.CELLS, query),
    )
    count = len(query.mappings) or len(inv.labels)
    scope = inv.scope(query)
    page, size = list_page(
        controls,
        query,
        lambda start, limit: inv.setup.investigate_pairs(scope, offset=start, limit=limit),
        ("rule-based cells" if rules else "mismatched cells")
        + f" across {count:,} selected comparison columns",
    )
    cells = ProjectionPage(
        page.scope,
        tuple(item for item in page.items if isinstance(item, CellRow)),
        page.total,
        page.offset,
    )

    def show(item: CellRow) -> TableRow:
        pair = item.pair
        row = {"Comparison column": inv.mapping(item.mapping), **keys_row(pair.keys, view)}
        if not pair.keys:
            row.update(
                {
                    "Source row": locator(pair.source),
                    "Target row": locator(pair.target),
                    "Working position": pair.comparison_position,
                }
            )
        row.update(comparand_row(item.source, item.target, view))
        if rules:
            row["Match reason"] = (
                "Matched after null preparation"
                if item.outcome is Outcome.NULL
                else CELL_LABELS[item.outcome]
            )
        return row

    selected = _pick(cells, size, controls, show, lambda item: (item.pair_id, item.mapping))
    if selected is not None:
        st.text(f"Comparison column · {inv.mapping(selected.mapping)}")
        if selected.pair.keys:
            table([keys_row(selected.pair.keys, "Both")])
        inspect_cell(
            inv.setup,
            selected.mapping,
            selected.pair_id,
            selected.pair.source,
            selected.pair.target,
            controls.child(f"cell-{selected.pair_id}-{selected.mapping.source.internal_id}"),
        )


def _records(inv: Investigation, controls: Controls) -> None:
    st.subheader("Paired records")
    outcome = st.selectbox(
        "Record outcome", tuple(OUTCOMES), **controls.input("outcome", "Mismatched records")
    )
    search = controls.search(inv.keyed)
    mappings = ()
    minimum = None
    if outcome in ("Mismatched records", "All paired records", "Retained conversion-error pairs"):
        mappings = tuple(
            st.multiselect(
                "Mismatched comparison columns",
                tuple(inv.labels),
                format_func=inv.mapping,
                placeholder="Any comparison column",
                **controls.input("mappings", []),
            )
        )
        minimum = (
            st.number_input(
                "Minimum mismatched columns",
                min_value=0,
                max_value=len(inv.labels),
                **controls.input("minimum", 0),
            )
            or None
        )
    sort, descending = controls.order(keyed=inv.keyed, mismatches=True)
    view = controls.values()
    query = PairQuery(
        PairView.RECORDS,
        mappings,
        search,
        OUTCOMES[outcome],
        min_mismatches=minimum,
        sort=sort,
        descending=descending,
    )
    _export(
        inv,
        controls,
        "Export filtered records",
        view,
        (
            ReportSection.MISMATCHES
            if query.outcome is RecordOutcome.MISMATCH
            else ReportSection.RECORDS,
            query,
        ),
    )
    scope = inv.scope(query)
    page, size = list_page(
        controls,
        query,
        lambda start, limit: inv.setup.investigate_pairs(scope, offset=start, limit=limit),
        "paired records",
    )
    pairs = ProjectionPage(
        page.scope,
        tuple(item for item in page.items if isinstance(item, PairRow)),
        page.total,
        page.offset,
    )

    def show(item: PairRow) -> TableRow:
        row = {
            **keys_row(item.pair.keys, view),
            "Source row": locator(item.pair.source),
            "Target row": locator(item.pair.target),
        }
        if item.pair.comparison_position is not None:
            row["Working position"] = item.pair.comparison_position
        row["Mismatched columns"] = item.mismatches
        row["Columns with differences"] = ", ".join(map(inv.mapping, item.mismatched_mappings))
        if outcome == "All paired records":
            row["Outcome"] = RECORD_LABELS[item.outcome]
        if outcome in ("All paired records", "Retained conversion-error pairs"):
            row["Conversion errors"] = item.error_cells
        return row

    selected = _pick(pairs, size, controls, show, lambda item: item.pair_id)
    if selected is not None:
        inspect_pair(
            inv.setup,
            inv.result,
            selected,
            view,
            controls.child(f"pair-{selected.pair_id}"),
            inv.mapping,
        )


def _originals(
    inv: Investigation,
    controls: Controls,
    query: OriginalQuery,
    view: ValueView,
    description: str,
    *,
    default: RecordFields = RecordFields.ORIGINAL,
) -> OriginalRow | None:
    if query.view is OriginalView.UNMATCHED:
        sides = (
            (ReportSection.SOURCE_ONLY, Side.SOURCE),
            (ReportSection.TARGET_ONLY, Side.TARGET),
        )
        _export(
            inv,
            controls,
            "Export unmatched records",
            view,
            *(
                (section, replace(query, side=side))
                for section, side in sides
                if query.side is None or query.side is side
            ),
        )
    elif (
        section := {
            OriginalView.INVALID_KEYS: ReportSection.INVALID_KEYS,
            OriginalView.DEDUPLICATION: ReportSection.DEDUPLICATION,
            OriginalView.TRACEABILITY: ReportSection.TRACEABILITY,
        }.get(query.view)
    ) is not None:
        _export(inv, controls, f"Export {description}", view, (section, query))
    scope = inv.scope(query)
    page, size = list_page(
        controls,
        query,
        lambda start, limit: inv.setup.investigate_originals(scope, offset=start, limit=limit),
        description,
    )

    def show(item: OriginalRow) -> TableRow:
        row = {
            **keys_row(item.keys, view),
            "Dataset side": str(item.reference.side),
            "Original row": locator(item.reference),
        }
        if item.working_position is not None:
            row["Working position"] = item.working_position
        if item.key_issues:
            row["Affected key component"] = ", ".join(
                field_label(issue.column) for issue in item.key_issues
            )
            row["Issue"] = " ".join(issue.reason for issue in item.key_issues)
        elif query.view is OriginalView.DEDUPLICATION and item.deduplication is not None:
            row["Action"] = "Removed" if item.deduplication.removed else "Kept"
            row["Reason"] = readable(item.deduplication.reason)
        else:
            row["Outcome"] = RECORD_LABELS[item.outcome]
        return row

    selected = _pick(
        page, size, controls, show, lambda item: (item.reference.side, item.reference.record_id)
    )
    if selected is not None:
        ref = selected.reference
        inspect_original(
            inv.setup,
            inv.result,
            ref,
            view,
            controls.child(f"original-{ref.side.name}-{ref.record_id}"),
            default=default,
            visibility=controls.child(f"visibility-{ref.side.name}")
            if query.view is OriginalView.UNMATCHED
            else None,
        )
    return selected


def _side(controls: Controls) -> Side | None:
    return cast(
        Side | None,
        st.selectbox(
            "Dataset side",
            (None, Side.SOURCE, Side.TARGET),
            format_func=lambda side: "Both sides" if side is None else str(side),
            **controls.input("side", None),
        ),
    )


def _groups(
    inv: Investigation, controls: Controls, view: OccurrenceView, side: Side | None = None
) -> None:
    query = OccurrenceQuery(view, side, controls.search(False))
    export_section = {
        OccurrenceView.SURPLUS: ReportSection.SURPLUS_GROUPS,
        OccurrenceView.RULES: ReportSection.RULE_MATCHES,
    }.get(view, ReportSection.GROUPS)
    export_values = controls.values()
    _export(
        inv,
        controls,
        "Export occurrence groups and contributors",
        export_values,
        (export_section, query),
    )
    scope = inv.scope(query)
    page, size = list_page(
        controls,
        query,
        lambda start, limit: inv.setup.investigate_occurrences(scope, offset=start, limit=limit),
        "occurrence groups",
    )
    selected = _pick(
        page,
        size,
        controls,
        lambda item: {
            "Group": item.group_id + 1,
            "Source occurrences": item.source_occurrences,
            "Target occurrences": item.target_occurrences,
            "Exact matches": item.exact_matches,
            "Matches with rules": item.rule_matches,
            "Source surplus": item.source_surplus,
            "Target surplus": item.target_surplus,
        },
        lambda item: item.group_id,
    )
    if selected is None:
        return
    detail = controls.child(f"group-{selected.group_id}")
    show_signature(
        inv.setup,
        inv.result.execution_id,
        selected.group_id,
        tuple(inv.labels),
        detail,
        inv.mapping,
    )
    st.caption(
        "The signature groups prepared values. Exact-first and rule-based counts describe attributed occurrences."
    )
    st.markdown("**Attributed contributing originals**")
    contributors = detail.child("contributors")
    _originals(
        inv,
        contributors,
        OriginalQuery(
            OriginalView.SURPLUS_CONTRIBUTORS
            if view is OccurrenceView.SURPLUS
            else OriginalView.OCCURRENCE_CONTRIBUTORS,
            side=side,
            group_id=selected.group_id,
        ),
        export_values,
        "contributing originals",
    )


def _unmatched(inv: Investigation, controls: Controls) -> None:
    st.subheader("Full-execution unmatched totals")
    records = inv.result.summary.records
    source, target = records.counts.source_only, records.counts.target_only
    for column, title, value in zip(
        st.columns(4),
        (
            SOURCE_ONLY,
            TARGET_ONLY,
            "Total Unmatched",
            "Overall Unmatched Rate",
        ),
        (
            f"{source:,}",
            f"{target:,}",
            f"{source + target:,}",
            format_percentage(records.overall_unmatched_rate.value),
        ),
        strict=True,
    ):
        column.metric(title, value)
    if records.overall_unmatched_rate.reason:
        st.caption(records.overall_unmatched_rate.reason)
    for name in controls.tabs(SOURCE_ONLY, TARGET_ONLY, ALL_UNMATCHED):
        side = {SOURCE_ONLY: Side.SOURCE, TARGET_ONLY: Side.TARGET}.get(name)
        section = controls.child(name)
        if inv.keyless:
            _groups(inv, section, OccurrenceView.SURPLUS, side)
        else:
            search = section.search(inv.keyed)
            sort, descending = section.order(keyed=inv.keyed)
            view = section.values()
            _originals(
                inv,
                section,
                OriginalQuery(
                    OriginalView.UNMATCHED,
                    side=side,
                    search=search,
                    sort=sort,
                    descending=descending,
                ),
                view,
                "unmatched records",
            )


def _duplicates(inv: Investigation, controls: Controls) -> None:
    search = controls.search(True)
    status = st.selectbox(
        "Group status",
        (None, *DuplicateStatus),
        format_func=lambda value: value or "All statuses",
        **controls.input("status", None),
    )
    query = DuplicateQuery(search, status)
    _export(inv, controls, "Export duplicate groups", "Prepared", (ReportSection.DUPLICATES, query))
    scope = inv.scope(query)
    page, size = list_page(
        controls,
        query,
        lambda start, limit: inv.setup.investigate_duplicates(scope, offset=start, limit=limit),
        "duplicate key groups",
    )
    selected = _pick(
        page,
        size,
        controls,
        lambda item: {
            **keys_row(item.keys, "Prepared"),
            "Source occurrences": item.source_occurrences,
            "Target occurrences": item.target_occurrences,
            "Resolution": item.status,
        },
        lambda item: item.reference,
    )
    if selected is not None:
        st.markdown("**Selected duplicate group**")
        st.text(
            f"Group reference · {selected.reference.side} original {selected.reference.record_id}"
        )
        st.text(f"Policy · {inv.result.settings.duplicates.residual}")
        st.caption(
            f"{selected.identical_first:,} identical-first pairs · {selected.unambiguous_residual:,} residual pairs"
            f" · {selected.unresolved:,} unresolved originals · {selected.excluded:,} excluded originals"
            f" · {selected.side_only:,} side-only originals"
        )
        st.markdown("**Contributing originals**")
        detail = controls.child(
            f"group-{selected.reference.side.name}-{selected.reference.record_id}"
        )
        _originals(
            inv,
            detail,
            OriginalQuery(
                OriginalView.DUPLICATE_CONTRIBUTORS,
                duplicate=selected.reference,
                side=_side(detail),
            ),
            detail.values(),
            "contributing originals",
        )


def _conversions(inv: Investigation, controls: Controls) -> None:
    query = DiagnosticQuery(_side(controls), controls.search(inv.keyed))
    _export(inv, controls, "Export conversion errors", "Original", (ReportSection.ERRORS, query))
    scope = inv.scope(query)
    affected = 0

    def fetch(start: int, limit: int) -> ProjectionPage[DiagnosticQuery, DiagnosticRow]:
        nonlocal affected
        result = inv.setup.investigate_diagnostics(scope, offset=start, limit=limit)
        affected = result.affected_records
        return result.page

    page, size = list_page(
        controls,
        query,
        fetch,
        "conversion diagnostic occurrences",
        extra=lambda: f"{affected:,} distinct affected originals in the filtered population.",
    )
    selected = _pick(
        page,
        size,
        controls,
        lambda item: {
            **keys_row(item.keys, "Original"),
            "Dataset side": str(item.reference.side),
            "Original row": locator(item.reference),
            "Affected column": field_label(item.column),
            **values(item.value, "Original", "Original value"),
            "Expected type": item.expected_type,
            "Reason": item.reason,
        },
        lambda item: (item.reference.side, item.reference.record_id, item.column),
    )
    if selected is not None:
        ref = selected.reference
        st.text(f"Primary record outcome · {RECORD_LABELS[selected.record_outcome]}")
        st.text(f"Affected column · {field_label(selected.column)} · {selected.reason}")
        if selected.roles:
            st.text("Preparation roles · " + ", ".join(str(role) for role in selected.roles))
        st.caption(
            "Determines the primary outcome" if selected.primary_roles else "Secondary diagnostic"
        )
        detail = controls.child(
            f"diagnostic-{ref.side.name}-{ref.record_id}-{selected.column.position}"
        )
        with st.expander("Diagnostic evidence", key=detail.key("open"), on_change="rerun") as panel:
            if panel.open:
                try:
                    field = inv.setup.inspect_diagnostic(
                        ref.execution_id, ref.side, ref.record_id, selected.column
                    )
                    if field.location.cell:
                        st.text(f"Worksheet cell {field.location.cell}")
                    if field.operand.normalization:
                        st.json(
                            {
                                "preparation": field.operand.normalization.string.model_dump(
                                    mode="json"
                                ),
                                "conversion": field.operand.normalization.conversion.model_dump(
                                    mode="json"
                                )
                                if field.operand.normalization.conversion
                                else None,
                            },
                            expanded=False,
                        )
                except ValueError as error:
                    st.warning(str(error))
                inspect_original(
                    inv.setup, inv.result, ref, "Both", detail, default=RecordFields.ERRORS
                )


def _quality(inv: Investigation, controls: Controls) -> None:
    st.subheader("Full-execution data quality")
    for dataset_side, quality, population in (
        (Side.SOURCE, inv.result.summary.source_quality, inv.result.counts.source),
        (Side.TARGET, inv.result.summary.target_quality, inv.result.counts.target),
    ):
        st.text(
            f"{dataset_side} · {population.quality_excluded:,} primary quality exclusions"
            f" · {quality.active_error_cells:,} active diagnostics on {quality.active_error_records:,} distinct originals"
        )
    names = (INVALID, DUPLICATES, CONVERSIONS) if inv.keyed else (CONVERSIONS,)
    for name in controls.tabs(*names):
        section = controls.child(name)
        if name == INVALID:
            side = _side(section)
            search = section.search(True)
            sort, descending = section.order(keyed=True)
            _originals(
                inv,
                section,
                OriginalQuery(
                    OriginalView.INVALID_KEYS, side, search, sort=sort, descending=descending
                ),
                section.values(),
                "invalid-key records",
            )
        elif name == DUPLICATES:
            _duplicates(inv, section)
        else:
            _conversions(inv, section)


def _audit(inv: Investigation, controls: Controls) -> None:
    definitions = inv.result.settings.duplicates
    enabled = tuple(side for side in Side if definitions.for_side(side).enabled)
    names = (DEDUP, RULES, TRACE, EXECUTION) if enabled else (RULES, TRACE, EXECUTION)
    for name in controls.tabs(*names):
        section = controls.child(name)
        if name == EXECUTION:
            export_shortcut(
                "Export execution details",
                section.key("export"),
                ExportIntent(
                    inv.result.execution_id,
                    ExportSettings(
                        ReportType.CUSTOM,
                        ReportFormat.EXCEL,
                        frozenset(
                            {
                                ReportSection.EXECUTION,
                                ReportSection.DATASETS,
                                ReportSection.CONFIGURATION,
                            }
                        ),
                    ),
                ),
            )
            show_execution_overview(inv.result, audit=True)
        elif name == RULES:
            if inv.keyless:
                _groups(inv, section, OccurrenceView.RULES)
            else:
                _cells(inv, section, rules=True)
        elif name == DEDUP:
            for dataset_side in enabled:
                counts = (
                    inv.result.counts.source
                    if dataset_side is Side.SOURCE
                    else inv.result.counts.target
                )
                st.text(
                    f"{dataset_side} · {counts.original - counts.deduplicated:,} retained after deduplication"
                    f" · {counts.deduplicated:,} removed"
                )
            side = _side(section) if len(enabled) == 2 else enabled[0]
            sort, descending = section.order(keyed=inv.keyed)
            row = _originals(
                inv,
                section,
                OriginalQuery(
                    OriginalView.DEDUPLICATION,
                    side,
                    section.search(inv.keyed),
                    sort=sort,
                    descending=descending,
                ),
                section.values(),
                "deduplication audit originals",
                default=RecordFields.DEDUPLICATION,
            )
            if row is not None and row.deduplication and row.deduplication.group_id is not None:
                detail = section.child(
                    f"audit-{row.reference.side.name}-{row.deduplication.group_id}"
                )
                with st.expander(
                    "Deduplication group contributors", key=detail.key("open"), on_change="rerun"
                ) as panel:
                    if panel.open:
                        _originals(
                            inv,
                            detail,
                            OriginalQuery(
                                OriginalView.DEDUPLICATION,
                                side=row.reference.side,
                                group_id=row.deduplication.group_id,
                            ),
                            "Both",
                            "deduplication group originals",
                            default=RecordFields.DEDUPLICATION,
                        )
        else:
            side = _side(section)
            search = section.search(inv.keyed)
            sort, descending = section.order(keyed=inv.keyed)
            _originals(
                inv,
                section,
                OriginalQuery(
                    OriginalView.TRACEABILITY, side, search, sort=sort, descending=descending
                ),
                section.values(),
                "original records",
            )


def _handoff(inv: Investigation, controls: Controls, intent: InvestigationIntent) -> None:
    scope = intent.scope
    if scope is InvestigationScope.COLUMN:
        controls.seed("section", COLUMN)
        column = controls.child(COLUMN)
        column.reset()
        column.seed("mappings", [intent.column])
    elif scope in (
        InvestigationScope.COMPARISON,
        InvestigationScope.EXACT,
        InvestigationScope.MISMATCH,
        InvestigationScope.ERROR_PAIRS,
    ):
        if inv.keyless:
            controls.seed("section", GROUP)
            controls.child(GROUP).seed(
                "group-view", "Exact groups" if scope is InvestigationScope.EXACT else "All groups"
            )
            return
        controls.seed("section", RECORD)
        record = controls.child(RECORD)
        record.reset()
        record.seed(
            "outcome",
            {
                InvestigationScope.COMPARISON: "All paired records",
                InvestigationScope.EXACT: "Exact matches",
                InvestigationScope.MISMATCH: "Mismatched records",
                InvestigationScope.ERROR_PAIRS: "Retained conversion-error pairs",
            }[scope],
        )
    else:
        section, tab = {
            InvestigationScope.RULES: (AUDIT, RULES),
            InvestigationScope.SOURCE_ONLY: (UNMATCHED, SOURCE_ONLY),
            InvestigationScope.TARGET_ONLY: (UNMATCHED, TARGET_ONLY),
            InvestigationScope.QUALITY: (QUALITY, INVALID if inv.keyed else CONVERSIONS),
            InvestigationScope.INVALID_KEYS: (QUALITY, INVALID),
            InvestigationScope.DUPLICATES: (QUALITY, DUPLICATES),
            InvestigationScope.CONVERSIONS: (QUALITY, CONVERSIONS),
            InvestigationScope.DEDUPLICATION: (AUDIT, DEDUP),
        }[scope]
        controls.seed("section", section)
        child = controls.child(section)
        child.child(tab).reset()
        child.seed("tab", tab)


def clear_investigation() -> None:
    for key in (
        "investigation_active_id",
        PREFERENCES,
        "investigation_intent_revision",
        "investigation_applied_revision",
        "result_investigation_intent",
        "result_investigation_origin",
    ):
        st.session_state.pop(key, None)


def show_investigation(setup: ComparisonSetup, result: RetainedResult) -> None:
    st.header("Mismatch analysis", anchor="mismatch-analysis")
    if not result.current:
        st.warning(
            "Previous result · inputs or settings changed. Investigation uses the pinned execution."
        )
    st.caption(
        f"Full execution · overall match rate {format_percentage(result.summary.records.overall_rate.value)}"
        f" · acceptance {result.summary.acceptance.verdict}"
    )
    names = Counter(label(mapping) for mapping, _ in result.rules)
    inv = Investigation(
        setup,
        result,
        {
            mapping: label(mapping, positions=names[label(mapping)] > 1)
            for mapping, _ in result.rules
        },
    )
    controls = Controls(f"r13-{result.execution_id}")
    if st.session_state.get("investigation_active_id") != result.execution_id:
        st.session_state.pop(PREFERENCES, None)
        st.session_state.pop("investigation_applied_revision", None)
        st.session_state["investigation_active_id"] = result.execution_id
    revision = st.session_state.get("investigation_intent_revision")
    intent = st.session_state.get("result_investigation_intent")
    if isinstance(intent, InvestigationIntent) and revision != st.session_state.get(
        "investigation_applied_revision"
    ):
        st.session_state["investigation_applied_revision"] = revision
        if intent.execution_id == result.execution_id and intent.mode == result.settings.mode:
            try:
                valid = setup.investigation_intent(intent.execution_id, intent.scope, intent.column)
                _handoff(inv, controls, valid)
            except ValueError:
                st.info("The dashboard investigation scope is no longer available.")
    default = GROUP if inv.keyless else COLUMN
    sections = (
        (default, UNMATCHED, QUALITY, AUDIT)
        if inv.keyless
        else (COLUMN, RECORD, UNMATCHED, QUALITY, AUDIT)
    )
    if inv.keyless:
        st.caption(
            "Column Analysis is unavailable in keyless mode. Group Analysis shows attributed occurrences."
        )
    section = st.radio(
        "Investigation section", sections, horizontal=True, **controls.input("section", default)
    )
    active = controls.child(section)
    st.button("Reset section filters", key=controls.key("reset"), on_click=active.reset)
    try:
        if section == COLUMN:
            _summary(inv, active.child("summary"))
            _cells(inv, active)
        elif section == RECORD:
            _records(inv, active)
        elif section == GROUP:
            group_view = st.selectbox(
                "Group outcome",
                ("All groups", "Surplus groups", "Exact groups"),
                **active.input("group-view", "All groups"),
            )
            _groups(
                inv,
                active,
                {
                    "All groups": OccurrenceView.ALL,
                    "Surplus groups": OccurrenceView.SURPLUS,
                    "Exact groups": OccurrenceView.EXACT,
                }[group_view],
            )
        elif section == UNMATCHED:
            _unmatched(inv, active)
        elif section == QUALITY:
            _quality(inv, active)
        else:
            _audit(inv, active)
    except ValueError as error:
        st.warning(str(error))
