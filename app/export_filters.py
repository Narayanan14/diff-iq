"""Edit and describe page-independent section queries for export."""

from dataclasses import replace
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction

import streamlit as st
from investigation_controls import RECORD_LABELS, Controls, label, preferences

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.sources import Side
from diffiq.services.export_projection import section_query
from diffiq.services.export_settings import DETAIL, ReportSection, SectionQuery
from diffiq.services.investigation_originals import (
    DiagnosticQuery,
    DuplicateQuery,
    DuplicateStatus,
    OccurrenceQuery,
    OccurrenceView,
    OriginalQuery,
)
from diffiq.services.investigation_pairs import PairQuery, PairView
from diffiq.services.investigation_queries import SortBy
from diffiq.services.reconciliation_results import RetainedResult


def difference_bound(value: str) -> Fraction | None:
    if not value.strip():
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError("Enter a finite decimal difference bound.") from None
    exponent = number.as_tuple().exponent
    if not isinstance(exponent, int) or abs(exponent) > 400:
        raise ValueError(
            "Enter a finite decimal difference bound with an exponent from −400 to 400."
        )
    return Fraction(number)


def _bound_text(value: Fraction | None) -> str:
    if value is None:
        return ""
    # Investigation bounds originate as finite decimals. Preserve their exact value.
    with localcontext() as context:
        context.prec = max(64, len(str(abs(value.numerator))) + len(str(value.denominator)))
        return str((Decimal(value.numerator) / Decimal(value.denominator)).normalize())


def describe_filter(query: SectionQuery | None) -> str:
    if query is None:
        return ""
    parts = []
    if query.search:
        parts.append(f"Search {query.search!r}")
    if isinstance(query, (OriginalQuery, DiagnosticQuery, OccurrenceQuery)) and query.side:
        parts.append(str(query.side))
    if isinstance(query, OriginalQuery) and query.group_id is not None:
        parts.append(f"Audit group {query.group_id + 1}")
    if isinstance(query, OccurrenceQuery):
        parts.append(query.view.value)
    if isinstance(query, DuplicateQuery) and query.status:
        parts.append(str(query.status))
    if isinstance(query, (PairQuery, OriginalQuery, DiagnosticQuery)) and query.outcome:
        parts.append(RECORD_LABELS[query.outcome])
    if isinstance(query, PairQuery):
        if query.mappings:
            parts.append(
                "Columns " + ", ".join(label(item, positions=True) for item in query.mappings)
            )
        if query.min_mismatches is not None:
            parts.append(f"At least {query.min_mismatches} mismatched columns")
        if query.min_difference is not None:
            parts.append(f"Minimum difference {_bound_text(query.min_difference)}")
        if query.max_difference is not None:
            parts.append(f"Maximum difference {_bound_text(query.max_difference)}")
    if isinstance(query, (PairQuery, OriginalQuery)):
        parts.append(f"{query.sort.value} · {'descending' if query.descending else 'ascending'}")
    return " · ".join(parts)


def _edit_query(
    controls: Controls, result: RetainedResult, default: SectionQuery, query: SectionQuery
) -> SectionQuery:
    search = st.text_input(
        "Search by key or original row"
        if result.keys
        else "Search by original row or record reference",
        max_chars=256,
        **controls.input("search", query.search),
    )
    if isinstance(query, DuplicateQuery):
        status = st.selectbox(
            "Group status",
            (None, *DuplicateStatus),
            format_func=lambda item: item or "All statuses",
            **controls.input("status", query.status),
        )
        return replace(query, search=search, status=status)
    if isinstance(query, (OriginalQuery, DiagnosticQuery, OccurrenceQuery)):
        side = query.side
        fixed_group = False
        if isinstance(query, OriginalQuery) and query.group_id is not None:
            fixed_group = st.checkbox(
                f"Restrict to {query.side} audit group {query.group_id + 1}",
                **controls.input("restrict-group", True),
            )
            if not fixed_group:
                query = replace(query, group_id=None)
        if not fixed_group and (not isinstance(default, OriginalQuery) or default.side is None):
            side = st.selectbox(
                "Dataset side",
                (None, *Side),
                format_func=lambda item: str(item) if item else "Both sides",
                **controls.input("side", side),
            )
        query = replace(query, side=side)
        if (
            isinstance(query, OccurrenceQuery)
            and isinstance(default, OccurrenceQuery)
            and default.view is OccurrenceView.ALL
        ):
            view = st.selectbox(
                "Group outcome",
                (OccurrenceView.ALL, OccurrenceView.EXACT),
                **controls.input("view", query.view),
            )
            query = replace(query, view=view)
    if isinstance(query, PairQuery):
        mappings = tuple(
            st.multiselect(
                "Comparison columns",
                tuple(mapping for mapping, _ in result.rules),
                format_func=lambda item: label(item, positions=True),
                **controls.input("mappings", list(query.mappings)),
            )
        )
        query = replace(query, mappings=mappings)
        if query.view is PairView.RECORDS:
            if isinstance(default, PairQuery) and default.outcome is None:
                outcome = st.selectbox(
                    "Record outcome",
                    (
                        None,
                        RecordOutcome.EXACT,
                        RecordOutcome.RULES,
                        RecordOutcome.MISMATCH,
                        RecordOutcome.ERROR,
                    ),
                    format_func=lambda item: RECORD_LABELS[item] if item else "All paired records",
                    **controls.input("outcome", query.outcome),
                )
                query = replace(query, outcome=outcome)
            minimum = st.number_input(
                "Minimum mismatched columns",
                min_value=0,
                max_value=len(result.rules),
                **controls.input("minimum", query.min_mismatches or 0),
            )
            query = replace(query, min_mismatches=minimum or None)
        if query.view is PairView.MISMATCHES and len(mappings) == 1:
            low = st.text_input(
                "Minimum difference",
                max_chars=64,
                **controls.input("low", _bound_text(query.min_difference)),
            )
            high = st.text_input(
                "Maximum difference",
                max_chars=64,
                **controls.input("high", _bound_text(query.max_difference)),
            )
            query = replace(
                query, min_difference=difference_bound(low), max_difference=difference_bound(high)
            )
        elif query.view is PairView.MISMATCHES:
            query = replace(query, min_difference=None, max_difference=None)
    if isinstance(query, (PairQuery, OriginalQuery)):
        options = [SortBy.REFERENCE]
        if result.settings.mode is ComparisonMode.KEY_BASED:
            options.append(SortBy.KEY)
        if isinstance(query, PairQuery):
            if query.view is PairView.RECORDS:
                options.append(SortBy.MISMATCHES)
            elif len(query.mappings) == 1:
                options.append(SortBy.MAGNITUDE)
        if preferences(controls.store).get(controls.key("sort"), query.sort) not in options:
            controls.seed("sort", SortBy.REFERENCE)
        sort = st.selectbox(
            "Sort by",
            options,
            **controls.input("sort", query.sort if query.sort in options else SortBy.REFERENCE),
        )
        descending = st.checkbox("Descending", **controls.input("descending", query.descending))
        return replace(
            query,
            search=search,
            sort=sort if sort is not None else SortBy.REFERENCE,
            descending=descending,
        )
    return replace(query, search=search)


def edit_filters(
    controls: Controls,
    result: RetainedResult,
    sections: frozenset[ReportSection],
    inherited: dict[ReportSection, SectionQuery],
) -> tuple[tuple[ReportSection, SectionQuery], ...]:
    st.caption(
        "Section filters apply across all qualifying entries. Full-execution metrics and acceptance remain the same."
    )
    selected = []
    for section in ReportSection:
        if section not in sections & DETAIL:
            continue
        name = section.value.replace("_", " ")
        section_controls = controls.child(f"filter-{section.value}")
        if st.checkbox(f"Filter {name}", **section_controls.input("enabled", section in inherited)):
            with st.expander(f"Filters for {name}", expanded=section in inherited):
                default = section_query(section, result.settings.mode)
                query = _edit_query(
                    section_controls, result, default, inherited.get(section, default)
                )
                selected.append((section, query))
    return tuple(selected)
