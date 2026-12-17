"""R12 presentation using only the immutable retained execution summary."""

from dataclasses import asdict, is_dataclass
from datetime import date
from decimal import Decimal
from html import escape
from json import dumps
from uuid import UUID

import plotly.graph_objects as go  # type: ignore[import-untyped]
import polars as pl
import streamlit as st
from metric_format import format_percentage
from pydantic import BaseModel
from workflow_navigation import export_shortcut

from diffiq.domain.acceptance import AcceptanceEvaluation, Criterion
from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.mapping import ColumnBinding, ColumnPair
from diffiq.domain.matching_inputs import RecordOutcome
from diffiq.domain.result_metrics import Metric
from diffiq.domain.schema import AmbiguousName
from diffiq.domain.sources import Side
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.export_projection import section_query
from diffiq.services.export_settings import (
    ExportIntent,
    ExportSettings,
    ReportFormat,
    ReportSection,
    ReportType,
    Values,
    preset,
)
from diffiq.services.investigation_originals import OccurrenceQuery, OccurrenceView
from diffiq.services.investigation_pairs import PairQuery, PairView
from diffiq.services.reconciliation_results import InvestigationScope, RetainedResult

_OUTCOME_LABELS = {
    Outcome.EXACT: "Exact matches",
    Outcome.NORMALIZED: "Normalized matches",
    Outcome.ROUNDED: "Rounded matches",
    Outcome.TOLERANCE: "Tolerance matches",
    Outcome.NULL: "Null matches",
    Outcome.VALUE_MISMATCH: "Value mismatches",
    Outcome.NULL_MISMATCH: "Null mismatches",
    Outcome.ERROR: "Conversion errors",
}
_COLORS = {
    "Exact matches": "#168477",
    "Matches with rules": "#4583c0",
    "Mismatched pairs": "#bd3c51",
    "Conversion-error pairs": "#a2630b",
    "Source only": "#8260ad",
    "Target only": "#b45d83",
    "Intentional deduplication": "#637686",
    "Quality exclusions": "#b34f32",
}


def _number(metric: Metric, *, rate: bool = False) -> str:
    if metric.value is None:
        return f"N/A · {metric.reason}"
    return format_percentage(metric.value) if rate else f"{metric.value:,}"


def _column_label(column: ColumnBinding) -> str:
    return f"{column.label} (column {column.position})"


def _pair_label(pair: ColumnPair) -> str:
    return f"{_column_label(pair.source)} ↔ {_column_label(pair.target)}"


def _json_value(value: object) -> object:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json")
    if is_dataclass(value) and not isinstance(value, type):
        return asdict(value)
    if isinstance(value, (UUID, Decimal, date)):
        return str(value)
    raise TypeError(f"Unsupported configuration type {type(value).__name__}")


def show_execution_overview(result: RetainedResult, *, audit: bool = False) -> None:
    st.subheader("Execution overview")
    if not result.current:
        st.warning("Retained result is stale. It belongs to the input versions and settings below.")
    st.text(f"Published status: {result.status.value}")
    st.text(f"Execution ID: {result.execution_id}")
    st.text(f"Result mode: {result.settings.mode.value.replace('_', ' ').title()}")
    st.text(
        f"Started {result.started_at.isoformat(timespec='seconds')} · {result.duration_seconds:.2f} s"
    )
    st.dataframe(
        [
            {
                "Side": side,
                "File": item.filename,
                "Worksheet": item.worksheet,
                "Original": counts.original,
                "Eligible": counts.eligible,
                "Version": str(item.version),
                **({"SHA-256": item.sha256} if audit else {}),
            }
            for side, item, counts in (
                ("Source", result.source, result.counts.source),
                ("Target", result.target, result.counts.target),
            )
        ],
        hide_index=True,
    )
    if audit:
        st.text(f"Acceptance · {result.summary.acceptance.verdict}")
        st.text(f"Result freshness · {'Current' if result.current else 'Stale'}")
        st.text(f"Overall comparison units · {result.summary.records.overall_units:,}")
        for item in (result.source, result.target):
            for warning in item.warnings:
                st.text(f"{item.side} parsing · {warning.code} · {warning.message}")
    if result.keys:
        with st.expander("Reconciliation keys"):
            for pair in result.keys:
                st.text(_pair_label(pair))
    with st.expander("Effective configuration"):
        st.json(
            dumps(
                {
                    "application_version": result.application_version,
                    "comparison_settings": result.settings,
                    "source_parsing": result.source.parsing_settings,
                    "target_parsing": result.target.parsing_settings,
                    "keys": result.keys,
                    "source_effective_normalization": result.source_normalization,
                    "target_effective_normalization": result.target_normalization,
                    "effective_comparison_rules": result.rules,
                },
                default=_json_value,
            ),
            expanded=False,
        )
    if result.diagnostics:
        with st.expander("Published result diagnostics"):
            for diagnostic in result.diagnostics:
                st.text(f"{diagnostic.code} · {diagnostic.message}")


def _show_acceptance(evaluation: AcceptanceEvaluation) -> None:
    st.markdown("**Acceptance evaluation**")
    st.text(f"{evaluation.settings.mode.value} · {evaluation.verdict.value}")
    st.caption(evaluation.reason)
    if not evaluation.criteria:
        return
    rows = []
    for item in evaluation.criteria:
        if isinstance(item.expected, bool):
            expected = "Yes" if item.expected else "No"
        elif isinstance(item.expected, Decimal):
            expected = f"≥ {item.expected}%"
        elif item.expected is not None:
            expected = f"≤ {item.expected}"
        else:
            expected = "Not configured"
        observed = _number(item.actual, rate=item.criterion is Criterion.OVERALL)
        if item.criterion is Criterion.QUALITY_GUARD:
            observed += " excluded originals"
        rows.append(
            {
                "Criterion": item.criterion.value,
                "Expected": expected,
                "Observed": observed,
                "Outcome": item.outcome.value,
                "Reason": item.reason,
            }
        )
    st.dataframe(rows, hide_index=True)


def _select_scope(
    setup: ComparisonSetup,
    result: RetainedResult,
    label: str,
    key: str,
    scopes: list[tuple[str, InvestigationScope, ColumnPair | None]],
) -> None:
    widget = f"{result.execution_id}_{key}"

    def select() -> None:
        index = st.session_state[widget]
        if index is not None:
            _, scope, column = scopes[index]
            try:
                st.session_state["result_investigation_intent"] = setup.investigation_intent(
                    result.execution_id, scope, column
                )
            except ValueError:
                st.session_state.pop("result_investigation_intent", None)
                st.session_state.pop("result_investigation_origin", None)
                return
            st.session_state["investigation_intent_revision"] = (
                st.session_state.get("investigation_intent_revision", 0) + 1
            )
            st.session_state["result_investigation_origin"] = widget
        elif st.session_state.get("result_investigation_origin") == widget:
            st.session_state.pop("result_investigation_intent", None)
            st.session_state.pop("result_investigation_origin", None)

    index = st.selectbox(
        label,
        list(range(len(scopes))),
        index=None,
        key=widget,
        format_func=lambda index: scopes[index][0],
        placeholder="Choose a scope",
        on_change=select,
    )
    if index is not None and st.session_state.get("result_investigation_origin") == widget:
        st.markdown("[Open mismatch analysis](#mismatch-analysis)")
        _, scope, column = scopes[index]
        _export_scope(result, widget, scope, column)


def _export_scope(
    result: RetainedResult, widget: str, scope: InvestigationScope, column: ColumnPair | None
) -> None:
    section = {
        InvestigationScope.COLUMN: ReportSection.CELLS,
        InvestigationScope.MISMATCH: ReportSection.MISMATCHES,
        InvestigationScope.RULES: ReportSection.RULE_MATCHES,
        InvestigationScope.INVALID_KEYS: ReportSection.INVALID_KEYS,
        InvestigationScope.DUPLICATES: ReportSection.DUPLICATES,
        InvestigationScope.CONVERSIONS: ReportSection.ERRORS,
        InvestigationScope.DEDUPLICATION: ReportSection.DEDUPLICATION,
        InvestigationScope.QUALITY: ReportSection.QUALITY,
        InvestigationScope.SOURCE_ONLY: ReportSection.SOURCE_ONLY,
        InvestigationScope.TARGET_ONLY: ReportSection.TARGET_ONLY,
    }.get(scope, ReportSection.RECORDS)
    mode = result.settings.mode
    if section is ReportSection.QUALITY:
        intent = ExportIntent(
            result.execution_id,
            ExportSettings(
                ReportType.CUSTOM,
                ReportFormat.EXCEL,
                frozenset({ReportSection.EXECUTION, section}),
            ),
        )
    else:
        if mode is ComparisonMode.KEYLESS:
            if section is ReportSection.RECORDS:
                section = ReportSection.GROUPS
            elif section in (ReportSection.SOURCE_ONLY, ReportSection.TARGET_ONLY):
                section = ReportSection.SURPLUS_GROUPS
        query = section_query(section, mode)
        if scope is InvestigationScope.EXACT:
            query = (
                OccurrenceQuery(OccurrenceView.EXACT)
                if mode is ComparisonMode.KEYLESS
                else PairQuery(PairView.RECORDS, outcome=RecordOutcome.EXACT)
            )
        elif scope is InvestigationScope.ERROR_PAIRS:
            query = PairQuery(PairView.RECORDS, outcome=RecordOutcome.ERROR)
        elif column is not None:
            query = PairQuery(PairView.MISMATCHES, mappings=(column,))
        elif section is ReportSection.SURPLUS_GROUPS:
            query = OccurrenceQuery(
                OccurrenceView.SURPLUS,
                Side.SOURCE if scope is InvestigationScope.SOURCE_ONLY else Side.TARGET,
            )
        intent = ExportIntent.from_investigation(
            result.execution_id, ReportFormat.EXCEL, section, query, Values.ORIGINAL
        )
    export_shortcut("Export selected dashboard scope", f"{widget}_export", intent)


def _show_summary(setup: ComparisonSetup, result: RetainedResult) -> None:
    st.subheader("Reconciliation summary")
    metrics = result.summary.records
    primary, unmatched, paired, total = st.columns(4)
    unmatched_rate = metrics.overall_unmatched_rate
    primary.metric(
        "Overall match rate",
        format_percentage(metrics.overall_rate.value),
        help="Matched units divided by compared pairs (or matched occurrences in keyless)"
        " plus both sides’ unmatched units.",
    )
    unmatched.metric(
        "Overall Unmatched Rate",
        format_percentage(unmatched_rate.value),
        help="Source-only and target-only units divided by all overall comparison units.",
    )
    paired.metric(
        "Paired match rate",
        format_percentage(metrics.paired_rate.value),
        help="Matched pairs divided by all compared pairs, including retained error pairs.",
    )
    total.metric("Total matches", f"{metrics.total_matches:,}")
    if metrics.overall_rate.reason:
        primary.caption(metrics.overall_rate.reason)
    if unmatched_rate.reason:
        unmatched.caption(unmatched_rate.reason)
    if metrics.paired_rate.reason:
        paired.caption(metrics.paired_rate.reason)
    counts = result.counts
    unit = "occurrences" if metrics.compared_pairs.value is None else "pairs"
    st.text(
        f"Exact matches: {counts.exact_matches:,} · Matches with rules: {counts.rule_matches:,} ({unit})"
    )
    st.text(f"Source only: {counts.source_only:,} · Target only: {counts.target_only:,}")
    if metrics.compared_pairs.value is not None:
        st.text(
            f"Compared pairs: {_number(metrics.compared_pairs)} · Mismatched pairs: "
            f"{_number(metrics.ordinary_mismatches)}"
        )
        st.text(f"Conversion-error pairs: {_number(metrics.retained_error_pairs)}")
    else:
        st.caption("Keyless results count occurrences and provide no paired-cell evidence.")
    st.table(
        [
            {
                "Side": "Source",
                "Eligible coverage": _number(metrics.source_eligible_coverage, rate=True),
                "Original coverage": _number(metrics.source_original_coverage, rate=True),
            },
            {
                "Side": "Target",
                "Eligible coverage": _number(metrics.target_eligible_coverage, rate=True),
                "Original coverage": _number(metrics.target_original_coverage, rate=True),
            },
        ]
    )
    st.caption(
        "Coverage rates divide the matched count by the corresponding side’s eligible or original population."
    )
    _show_acceptance(result.summary.acceptance)
    _select_scope(
        setup,
        result,
        "Summary investigation scope",
        "summary_scope",
        [
            ("All comparison units", InvestigationScope.COMPARISON, None),
            ("Quality exclusions", InvestigationScope.QUALITY, None),
        ],
    )


def _show_outcomes(setup: ComparisonSetup, result: RetainedResult) -> None:
    st.subheader("Record outcome distribution")
    metrics, counts = result.summary.records, result.counts
    outcomes = [
        ("Exact matches", counts.exact_matches, InvestigationScope.EXACT),
        ("Matches with rules", counts.rule_matches, InvestigationScope.RULES),
        ("Source only", counts.source_only, InvestigationScope.SOURCE_ONLY),
        ("Target only", counts.target_only, InvestigationScope.TARGET_ONLY),
    ]
    if counts.mismatch_pairs is not None and counts.conversion_error_pairs is not None:
        outcomes += [
            ("Mismatched pairs", counts.mismatch_pairs, InvestigationScope.MISMATCH),
            (
                "Conversion-error pairs",
                counts.conversion_error_pairs,
                InvestigationScope.ERROR_PAIRS,
            ),
        ]
    st.caption(
        "One unit per established pair or matched occurrence, plus one per unmatched record or surplus occurrence."
    )
    donut = go.Figure(
        go.Pie(
            labels=[label for label, _, _ in outcomes],
            values=[count for _, count, _ in outcomes],
            marker={"colors": [_COLORS[label] for label, _, _ in outcomes]},
            sort=False,
            hole=0.56,
            hovertemplate="%{label}: %{value}<extra></extra>",
            texttemplate=["%{percent}" if count else "" for _, count, _ in outcomes],
        )
    )
    donut.update_layout(height=330, margin={"l": 12, "r": 12, "t": 18, "b": 16})
    if metrics.overall_units:
        st.plotly_chart(donut, key=f"{result.execution_id}_outcomes")
    else:
        st.info("There are no eligible comparison units for this execution.")
    st.dataframe(
        [{"Outcome": label, "Units": count} for label, count, _ in outcomes], hide_index=True
    )
    _select_scope(
        setup,
        result,
        "Outcome chart investigation scope",
        "outcome_scope",
        [(label, scope, None) for label, _, scope in outcomes],
    )


def _show_schema(result: RetainedResult) -> None:
    st.subheader("Schema comparison summary")
    schema = result.summary.schema
    original, mapping = schema.original, schema.mapping
    st.text(
        f"Source columns: {len(original.source)} · Target columns: {len(original.target)}"
        f" · Mapped: {len(mapping.valid)} · Unmapped: {len(mapping.unmapped)}"
    )
    st.text(
        f"Original source-only columns: {len(original.source_only)} · Target-only: {len(original.target_only)}"
        f" · Ambiguous groups: {len(original.ambiguous)}"
    )
    st.text(
        f"Column order differs: {'Yes' if original.order_differs else 'No'}"
        f" · Unresolved findings: {schema.unresolved_count}"
    )
    resolved = set(schema.resolved_types)
    unresolved = dict(schema.unresolved_types)
    findings = dict(mapping.type_findings)
    with st.expander("Mappings, exclusions and schema details"):
        rows = [
            {
                "Mapping": _pair_label(item.pair),
                "Ordinary comparison": "Included" if item.compare else "Explicitly excluded",
                "Original type finding": findings.get(item.pair, ""),
                "Resolution": (
                    "Resolved by preparation"
                    if item.pair in resolved
                    else "Unresolved"
                    if item.pair in unresolved
                    else "—"
                ),
            }
            for item in mapping.valid
        ]
        st.dataframe(rows, hide_index=True)
        unmapped = set(mapping.unresolved)
        excluded = set(mapping.exclusions)
        st.dataframe(
            [
                {
                    "Side": side.value,
                    "Column": _column_label(column),
                    "Mapping status": "Explicitly excluded"
                    if (side, column) in excluded
                    else "Unresolved"
                    if (side, column) in unmapped
                    else "Unmapped, structurally aligned",
                }
                for side, column in (*mapping.unmapped, *mapping.exclusions)
            ],
            hide_index=True,
        )
        details = [
            {"Finding": label, "Columns": ", ".join(column.descriptor.label for column in columns)}
            for label, columns in (
                ("Original source-only", original.source_only),
                ("Original target-only", original.target_only),
            )
            if columns
        ]
        for group in original.ambiguous:
            for side, columns in (("Source", group.source), ("Target", group.target)):
                if columns:
                    details.append(
                        {
                            "Finding": f"{side} · "
                            + (", ".join(AmbiguousName.issues(columns)) or "Ambiguous counterpart"),
                            "Columns": ", ".join(column.descriptor.label for column in columns),
                        }
                    )
        details.extend(
            {"Finding": item.type_finding.value, "Columns": item.source.descriptor.label}
            for item in original.common
        )
        if details:
            st.dataframe(details, hide_index=True)


def _show_columns(setup: ComparisonSetup, result: RetainedResult) -> None:
    st.subheader("Column comparison statistics")
    columns = result.summary.columns
    if columns is None:
        st.caption("N/A · Ordinary column statistics are inapplicable in keyless mode.")
        return
    st.caption(
        "Rates use all evaluated pairs for the column. Several cells in one pair can mismatch, "
        "and conversion errors are counted separately."
    )
    if columns and not columns[0].evaluated:
        st.caption("N/A · There were no evaluated pairs for these columns.")
    ranked = [column for column in columns if column.mismatches][:20]
    if ranked:
        ranking = go.Figure(
            go.Bar(
                x=[column.mismatches for column in reversed(ranked)],
                y=[escape(_pair_label(column.mapping)) for column in reversed(ranked)],
                orientation="h",
                marker_color=_COLORS["Mismatched pairs"],
            )
        )
        ranking.update_layout(
            height=max(230, 30 * len(ranked)),
            xaxis_title="Ordinary mismatched cells",
            yaxis={"automargin": True},
            title="Columns with the most ordinary mismatches (up to 20)",
        )
        st.plotly_chart(ranking, key=f"{result.execution_id}_ranking")
    st.dataframe(
        [
            {
                "Mapping": _pair_label(column.mapping),
                "Evaluated": column.evaluated,
                "Match rate": _number(column.match_rate, rate=True),
                "Mismatch rate": _number(column.mismatch_rate, rate=True),
                "Conversion-error rate": _number(column.error_rate, rate=True),
                "Mismatches": column.mismatches,
                **{_OUTCOME_LABELS[outcome]: count for outcome, count in column.outcomes},
            }
            for column in columns
        ],
        hide_index=True,
    )
    if columns:
        with st.expander("Column outcome percentages"):
            st.dataframe(
                [
                    {
                        "Mapping": _pair_label(column.mapping),
                        **{
                            _OUTCOME_LABELS[outcome]: _number(rate, rate=True)
                            for outcome, rate in column.outcome_rates
                        },
                    }
                    for column in columns
                ],
                hide_index=True,
            )
    if columns:
        _select_scope(
            setup,
            result,
            "Column table investigation scope",
            "column_scope",
            [
                (_pair_label(column.mapping), InvestigationScope.COLUMN, column.mapping)
                for column in columns
            ],
        )


def _show_quality(setup: ComparisonSetup, result: RetainedResult) -> None:
    st.subheader("Data quality and preprocessing")
    counts, summary = result.counts, result.summary
    original_rows = []
    detailed_rows = []
    evidence_rows: list[dict[str, str | bool | int]] = []
    for side, population, quality, surplus in (
        ("Source", counts.source, summary.source_quality, counts.source_only),
        ("Target", counts.target, summary.target_quality, counts.target_only),
    ):
        original_rows.append(
            {
                "Side": side,
                "Original": population.original,
                "Eligible": population.eligible,
                "Exact matches": counts.exact_matches,
                "Matches with rules": counts.rule_matches,
                "Mismatched pairs": counts.mismatch_pairs,
                "Conversion-error pairs": counts.conversion_error_pairs,
                "Side only": surplus,
                "Intentional deduplication": population.deduplicated,
                "Quality exclusions": population.quality_excluded,
                "Total outside eligibility": population.deduplicated + population.quality_excluded,
            }
        )
        detailed_rows.append(
            {
                "Side": side,
                "Invalid reconciliation keys": quality.invalid_keys
                if quality.prepared_duplicates is not None
                else None,
                "Matching-key conversion exclusions": quality.key_conversion_exclusions
                if quality.prepared_duplicates is not None
                else None,
                "Signature conversion exclusions": quality.signature_conversion_exclusions
                if summary.columns is None
                else None,
                "Duplicate exclusions": quality.duplicate_exclusions
                if quality.prepared_duplicates is not None
                else None,
                "Unresolved duplicate originals": quality.unresolved_duplicate_records
                if quality.prepared_duplicates is not None
                else None,
                "Active error cells": quality.active_error_cells,
                "Distinct originals with active errors": quality.active_error_records,
                "Secondary diagnostic cells": quality.secondary_error_cells,
                "Distinct originals with secondary diagnostics": quality.secondary_error_records,
                "Excel error cells": quality.excel_error_cells,
                "Excel error originals": quality.excel_error_records,
                "Originals with primary Excel error evidence": quality.primary_excel_error_records,
                "Secondary Excel error cells": quality.secondary_excel_error_cells,
                "Originals with secondary Excel errors": quality.secondary_excel_error_records,
            }
        )
        evidence_rows.extend(
            {
                "Side": side,
                "Role": item.role.value if item.role else "Inactive or excluded-only",
                "Reason": item.kind.value,
                "Determining disposition": item.disposition,
                "Primary role": item.primary_role,
                "Occurrences": item.occurrences,
                "Distinct affected originals": item.affected_records,
            }
            for item in quality.errors
        )
    st.caption(
        "Original-record accounting by side. Intentional removals and quality exclusions sit outside eligibility."
    )
    st.dataframe(original_rows, hide_index=True)
    chart = go.Figure()
    fields = [
        "Exact matches",
        "Matches with rules",
        "Mismatched pairs",
        "Conversion-error pairs",
        "Side only",
        "Intentional deduplication",
        "Quality exclusions",
    ]
    for name in fields:
        values = [row[name] for row in original_rows]
        if any(values):
            chart.add_bar(
                name=name,
                x=["Source", "Target"],
                y=values,
                marker_color=_COLORS["Source only" if name == "Side only" else name],
            )
    if chart.data:
        chart.update_layout(
            barmode="stack", height=300, yaxis_title="Original records", margin={"t": 14, "b": 16}
        )
        st.plotly_chart(chart, key=f"{result.execution_id}_accountability")
    st.dataframe(detailed_rows, hide_index=True)
    scopes: list[tuple[str, InvestigationScope, ColumnPair | None]] = []
    if result.keys:
        scopes.extend(
            [
                ("Invalid keys", InvestigationScope.INVALID_KEYS, None),
                ("Duplicate issues", InvestigationScope.DUPLICATES, None),
            ]
        )
    scopes.append(("Conversion errors", InvestigationScope.CONVERSIONS, None))
    if result.settings.duplicates.source.enabled or result.settings.duplicates.target.enabled:
        scopes.append(("Deduplicated records", InvestigationScope.DEDUPLICATION, None))
    _select_scope(setup, result, "Data quality investigation scope", "quality_scope", scopes)
    with st.expander("Duplicate, deduplication and diagnostic details"):
        grouped = []
        for side, quality in (
            ("Source", summary.source_quality),
            ("Target", summary.target_quality),
        ):
            for stage, stats in (
                ("Prepared reconciliation keys", quality.prepared_duplicates),
                ("Unresolved reconciliation keys", quality.unresolved_duplicates),
                ("Configured deduplication", quality.deduplication_duplicates),
            ):
                if stats is not None:
                    grouped.append(
                        {
                            "Side": side,
                            "Stage": stage,
                            "Groups": stats.groups,
                            "Members": stats.members,
                            "Excess": stats.excess,
                        }
                    )
        if grouped:
            st.dataframe(grouped, hide_index=True)
        st.dataframe(
            [
                {
                    "Side": side,
                    "Normalization collisions": quality.normalization_collisions,
                    "Unresolved requested deduplication groups": quality.unresolved_deduplication_groups,
                    "Originals with deduplication input issues": quality.deduplication_input_issue_records,
                }
                for side, quality in (
                    ("Source", summary.source_quality),
                    ("Target", summary.target_quality),
                )
            ],
            hide_index=True,
        )
        if evidence_rows:
            st.caption(
                "Role buckets can overlap. The side totals count distinct affected originals independently."
            )
            st.dataframe(pl.DataFrame(evidence_rows), hide_index=True)


def show_dashboard(setup: ComparisonSetup, result: RetainedResult) -> None:
    prior = st.session_state.get("result_investigation_intent")
    if prior is not None and prior.execution_id != result.execution_id:
        del st.session_state["result_investigation_intent"]
        st.session_state.pop("result_investigation_origin", None)
    st.subheader("Authoritative result")
    export_shortcut(
        "Export reconciliation summary",
        f"{result.execution_id}_export_summary",
        ExportIntent(
            result.execution_id,
            ExportSettings(
                ReportType.SUMMARY,
                ReportFormat.EXCEL,
                preset(ReportType.SUMMARY, frozenset(ReportSection)),
            ),
        ),
    )
    show_execution_overview(result)
    _show_summary(setup, result)
    _show_outcomes(setup, result)
    _show_schema(result)
    _show_columns(setup, result)
    _show_quality(setup, result)
