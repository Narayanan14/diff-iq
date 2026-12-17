"""Streamlit configuration, preview and delivery of result-scoped reports."""

from dataclasses import replace

import streamlit as st
from export_download import artifact_download
from export_filters import describe_filter, edit_filters
from investigation_controls import Controls
from metric_format import format_percentage
from workflow_navigation import EXPORT_HANDOFF, navigate

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.execution import ExecutionFailure
from diffiq.domain.mapping import ColumnBinding
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.export_projection import Coverage, ReportPreview
from diffiq.services.export_service import ExportFailure, ExportRejected, ExportStage
from diffiq.services.export_settings import (
    DETAIL,
    CsvOptions,
    ExcelOptions,
    ExportIntent,
    ExportSettings,
    FormatOptions,
    HtmlOptions,
    JsonOptions,
    PdfOptions,
    RecordLayout,
    ReportFormat,
    ReportSection,
    ReportType,
    Scope,
    Values,
    applicable_sections,
    preset,
)
from diffiq.services.reconciliation_results import RetainedResult

_FORMATS = dict(zip(ReportFormat, ("Excel", "CSV", "JSON", "PDF", "HTML"), strict=True))
_DESCRIPTIONS = {
    ReportType.SUMMARY: "Management overview with metrics, acceptance, schema and data quality.",
    ReportType.DETAILED: "Evaluated records or groups, discrepancies, quality and audit evidence.",
    ReportType.DISCREPANCY: "Mismatches, unmatched results, schema discrepancies and quality issues.",
    ReportType.CUSTOM: "Choose compatible sections. Required execution and record evidence is included.",
}
_STAGES = {
    ExportStage.PLANNING: "Resolving scope and checking capacity",
    ExportStage.WRITING: "Writing report files",
    ExportStage.VALIDATING: "Checking report integrity",
}
_EXECUTION = "export_execution"
_PREVIEW = "export_preview"
_FAILURE = "export_failure"
_PREFERENCES = "export_preferences"


def section_label(section: ReportSection) -> str:
    return section.value.replace("_", " ").capitalize()


def _overview(setup: ComparisonSetup, result: RetainedResult) -> None:
    st.subheader("Execution Overview")
    st.text(f"Execution {result.execution_id} · {result.started_at.isoformat(timespec='seconds')}")
    st.text(
        f"{result.settings.mode.value.replace('_', ' ').title()} · "
        f"{result.settings.schema.policy.value} schema"
    )
    st.text(f"Execution status · {result.status.value}")
    st.text(f"Acceptance verdict · {result.summary.acceptance.verdict}")
    records = result.summary.records
    st.metric("Overall match rate", format_percentage(records.overall_rate.value))
    st.text(f"Overall comparison units · {records.overall_units:,}")
    st.text(
        f"Matched · {records.total_matches:,} · Source only · {records.counts.source_only:,}"
        f" · Target only · {records.counts.target_only:,}"
    )
    for dataset, counts in (
        (result.source, result.counts.source),
        (result.target, result.counts.target),
    ):
        worksheet = f" · Worksheet {dataset.worksheet}" if dataset.worksheet else ""
        st.text(
            f"{dataset.side} · {dataset.filename}{worksheet} · {counts.original:,} original · {counts.eligible:,} eligible"
        )
        for warning in dataset.warnings:
            st.text(warning.message)
    if not result.current:
        st.warning(
            "Stale result. The inputs or execution settings have changed. This report uses "
            "the inputs and effective configuration from the execution shown above."
        )
    state = setup.execution_state
    if state is not None and isinstance(state.status, ExecutionFailure):
        st.warning(
            "The latest reconciliation attempt failed. Reports use the previous successful result."
        )
        for diagnostic in state.diagnostics:
            st.text(diagnostic.message)
    for diagnostic in result.diagnostics:
        st.text(diagnostic.message)


def _format_options(
    controls: Controls, fmt: ReportFormat, sections: frozenset[ReportSection]
) -> tuple[FormatOptions, RecordLayout, int | None, bool]:
    kind = controls.child(fmt.value)
    layout = RecordLayout.SUMMARY
    limit = None
    full = False
    charts = True
    with st.expander(f"{_FORMATS[fmt]} preferences"):
        if (
            fmt in (ReportFormat.EXCEL, ReportFormat.PDF, ReportFormat.HTML)
            and ReportSection.SUMMARY in sections
        ):
            charts = st.checkbox("Include charts", **kind.input("charts", True))
        if fmt is ReportFormat.EXCEL and ReportSection.RECORDS in sections:
            layout = st.selectbox(
                "Evaluated Records layout",
                tuple(RecordLayout),
                format_func=lambda item: {
                    RecordLayout.SUMMARY: "Record Summary",
                    RecordLayout.SIDE_BY_SIDE: "Side-by-Side Values",
                    RecordLayout.BOTH: "Both",
                }[item],
                **kind.input("layout", RecordLayout.SUMMARY),
            )
        if fmt is ReportFormat.PDF:
            st.caption(
                "PDF uses an embedded font with limited character coverage. Choose Excel or HTML if the text cannot be rendered."
            )
        if fmt is ReportFormat.HTML:
            st.caption(
                "The report is self-contained and works offline. Search operates on exported entries. Aggregate metrics describe the full execution."
            )
        if sections & DETAIL and fmt is not ReportFormat.PDF:
            if fmt is not ReportFormat.HTML:
                full = st.checkbox(
                    "Include full detail", **kind.input("full", fmt is not ReportFormat.EXCEL)
                )
                st.caption(
                    "Full detail is subject to export capacity. If rejected, choose fewer entries or sections."
                )
            if not full:
                # Streamlit transports these integers through JavaScript.
                limit = st.number_input(
                    "Entries per detail section",
                    min_value=1,
                    max_value=100 if fmt is ReportFormat.HTML else (1 << 53) - 1,
                    step=1,
                    **kind.input("limit", 100 if fmt is ReportFormat.HTML else 10_000),
                )
                if fmt is ReportFormat.HTML:
                    st.caption("The limit also bounds contributors within applicable sections.")
        match fmt:
            case ReportFormat.EXCEL:
                options: FormatOptions = ExcelOptions(charts)
            case ReportFormat.PDF:
                options = PdfOptions(
                    st.checkbox("Landscape pages", **kind.input("landscape", False)), charts
                )
            case ReportFormat.HTML:
                options = HtmlOptions(charts)
            case ReportFormat.JSON:
                options = JsonOptions(
                    st.checkbox("Pretty-print JSON", **kind.input("pretty", True))
                )
            case ReportFormat.CSV:
                delimiter = st.selectbox(
                    "CSV delimiter",
                    ("Comma", "Tab", "Semicolon", "Pipe", "Custom"),
                    **kind.input("delimiter", "Comma"),
                )
                separator = (
                    st.text_input(
                        "Custom delimiter", max_chars=1, **kind.input("custom-delimiter", "")
                    )
                    if delimiter == "Custom"
                    else {"Comma": ",", "Tab": "\t", "Semicolon": ";", "Pipe": "|"}[delimiter]
                )
                encoding = st.selectbox(
                    "CSV encoding",
                    ("utf-8-sig", "utf-8", "utf-16", "cp1252"),
                    **kind.input("encoding", "utf-8-sig"),
                )
                package = st.checkbox("Include ZIP bundle", **kind.input("zip", True))
                raw = st.checkbox("Raw CSV values", **kind.input("raw", False))
                acknowledged = False
                if raw:
                    st.warning("Spreadsheet applications can execute formulas in raw CSV values.")
                    acknowledged = st.checkbox(
                        "I acknowledge the spreadsheet formula risk",
                        **kind.input("acknowledge", False),
                    )
                st.caption(
                    r"Null is encoded as \N. Empty text is an empty field and literal leading backslashes are escaped."
                )
                options = CsvOptions(separator, encoding, raw, package, acknowledged)
    return options, layout, limit, full


def _optional_columns(
    controls: Controls,
    result: RetainedResult,
    sections: frozenset[ReportSection],
    fmt: ReportFormat,
    layout: RecordLayout,
) -> tuple[ColumnBinding, ...] | None:
    record_fields = {
        ReportSection.MISMATCHES,
        ReportSection.SOURCE_ONLY,
        ReportSection.TARGET_ONLY,
        ReportSection.DEDUPLICATION,
        ReportSection.GROUPS,
        ReportSection.SURPLUS_GROUPS,
        ReportSection.DUPLICATES,
        ReportSection.TRACEABILITY,
    }
    if fmt is not ReportFormat.EXCEL or layout is not RecordLayout.SUMMARY:
        record_fields.add(ReportSection.RECORDS)
    if result.settings.mode is ComparisonMode.KEYLESS:
        record_fields.add(ReportSection.RULE_MATCHES)
    if not sections & record_fields:
        return None
    with st.expander("Business columns"):
        if not st.checkbox("Choose business columns", **controls.input("choose-columns", False)):
            return None
        labels = {
            ColumnBinding(
                dataset.version, column.internal_id, column.label, column.position
            ): f"{dataset.side} · {column.label} (column {column.position})"
            for dataset in (result.source, result.target)
            for column in dataset.columns
        }
        st.caption(
            "Required keys, outcomes, rule evidence and original record references are included automatically."
        )
        return tuple(
            st.multiselect(
                "Optional business columns",
                tuple(labels),
                format_func=labels.__getitem__,
                **controls.input("columns", list(labels)),
            )
        )


def _configuration(
    controls: Controls, result: RetainedResult, base: ExportSettings
) -> ExportSettings:
    rules = result.settings.duplicates
    applicable = applicable_sections(
        result.settings.mode, deduplication=rules.source.enabled or rules.target.enabled
    )
    choices = tuple(
        section
        for section in ReportSection
        if section in applicable and section is not ReportSection.EXECUTION
    )
    st.subheader("Report Configuration")

    def select_preset() -> None:
        controls.remember("type")
        kind = st.session_state[controls.key("type")]
        controls.seed(
            "sections", [section for section in choices if section in preset(kind, applicable)]
        )

    controls.input("type", base.report_type)
    kind = st.selectbox(
        "Report type",
        tuple(ReportType),
        format_func=lambda item: item.value.title(),
        key=controls.key("type"),
        on_change=select_preset,
    )
    kind = kind or base.report_type
    st.caption(_DESCRIPTIONS[kind])
    fmt = st.selectbox(
        "Format",
        tuple(ReportFormat),
        format_func=_FORMATS.__getitem__,
        **controls.input("format", base.format),
    )
    scope = st.radio(
        "Export scope",
        tuple(Scope),
        format_func=lambda item: f"{item.value.title()} Results",
        horizontal=True,
        **controls.input("scope", base.scope),
    )
    st.subheader("Report Customization and Coverage")
    st.caption("Execution details are required and always included.")

    def select_sections() -> None:
        controls.remember("sections")
        selected = frozenset(st.session_state[controls.key("sections")]) | {ReportSection.EXECUTION}
        if selected != preset(st.session_state[controls.key("type")], applicable):
            controls.seed("type", ReportType.CUSTOM)

    controls.input("sections", [section for section in choices if section in base.sections])
    sections = frozenset(
        st.multiselect(
            "Additional report sections",
            choices,
            format_func=section_label,
            key=controls.key("sections"),
            on_change=select_sections,
        )
    ) | {ReportSection.EXECUTION}
    values = Values.ORIGINAL
    if sections & DETAIL:
        values = st.radio(
            "Value representation",
            tuple(Values),
            horizontal=True,
            format_func=lambda item: item.value.title(),
            **controls.input("values", base.values),
        )
    filters = (
        edit_filters(controls, result, sections, dict(base.filters))
        if scope is Scope.FILTERED
        else ()
    )
    options, layout, limit, full = _format_options(controls, fmt, sections)
    columns = _optional_columns(controls, result, sections, fmt, layout)
    filename = st.text_input(
        "Custom filename (optional)",
        max_chars=120,
        placeholder=f"Use the .{fmt.value} extension",
        **controls.input("filename", ""),
    )
    settings = ExportSettings(
        kind,
        fmt,
        sections,
        scope,
        filters,
        values,
        columns,
        layout,
        limit,
        full,
        options,
        filename or None,
    )
    return replace(settings, report_type=settings.validate(applicable))


def _coverage(preview: ReportPreview) -> None:
    metadata = preview.metadata
    settings = metadata.settings
    st.caption(
        f"{metadata.report_type.value.title()} · {_FORMATS[settings.format]} · "
        f"{settings.scope.value.title()} Results · {settings.values.value.title()} values · "
        f"Execution {metadata.execution_id}"
    )
    st.caption(
        "Available counts describe the execution. Filters and limits affect exported detail only."
    )
    rows = []

    def row(name: str, coverage: Coverage, query: str = "") -> dict[str, object]:
        return {
            "Section": name,
            "Available": coverage.available,
            "After filters": coverage.filtered,
            "To export": coverage.selected,
            "Omitted by limit": coverage.excluded,
            "Detail limit": coverage.limit,
            "Coverage": format_percentage(coverage.percentage.value),
            "Applied scope": query,
        }

    for item in preview.sections:
        name = section_label(item.section)
        rows.append(row(name, item.entries, describe_filter(item.query)))
        if item.contributors is not None:
            rows.append(row(f"{name} · contributors", item.contributors))
    st.dataframe(rows, hide_index=True)


def _downloads(setup: ComparisonSetup) -> None:
    bundle = setup.exports.bundle()
    if bundle is None:
        return
    st.markdown("**Available report files**")
    meta = bundle.preview.metadata
    st.text(
        f"{meta.report_type.value.title()} · {_FORMATS[meta.settings.format]} · "
        f"{meta.settings.scope.value.title()} Results · Generated {bundle.generated_at.isoformat(timespec='seconds')}"
    )
    st.text(f"Execution {meta.execution_id}")
    if bundle.outdated:
        st.warning("Outdated report settings. These files are from the previous generation.")
    else:
        st.caption("These files match the current report settings.")
    st.caption("Downloads can contain sensitive dataset values. Store and share them securely.")
    for artifact in bundle.artifacts:
        st.text(f"{artifact.name} · {artifact.size:,} bytes")
        artifact_download(setup.exports, bundle.generation_id, artifact)


def show_export(setup: ComparisonSetup) -> None:
    st.header("Export & Reporting")
    result = setup.retained_result()
    handoff = st.session_state.pop(EXPORT_HANDOFF, None)
    controls = Controls("r14", _PREFERENCES)
    valid_handoff = (
        isinstance(handoff, ExportIntent)
        and result is not None
        and handoff.execution_id == result.execution_id
    )
    execution = result.execution_id if result is not None else None
    if valid_handoff or st.session_state.get(_EXECUTION) != execution:
        controls.reset()
        st.session_state.pop(_PREVIEW, None)
        st.session_state.pop(_FAILURE, None)
        st.session_state.pop("export_base", None)
        st.session_state[_EXECUTION] = execution
    if result is None:
        st.info(
            "No successful reconciliation result is available. Complete a reconciliation to generate reports."
        )
        st.button("Go to Reconciliation", on_click=navigate, args=("Reconciliation",))
        return
    if setup.export_has_unapplied_settings:
        result = replace(result, current=False)
        st.caption("Your draft settings have unapplied changes.")
    if valid_handoff:
        st.session_state["export_base"] = handoff.settings
    base = st.session_state.get(
        "export_base",
        ExportSettings(
            ReportType.SUMMARY,
            ReportFormat.EXCEL,
            preset(ReportType.SUMMARY, frozenset(ReportSection)),
        ),
    )
    _overview(setup, result)
    intent = None
    try:
        intent = ExportIntent(result.execution_id, _configuration(controls, result, base))
        setup.exports.settings_changed(intent)
    except ValueError as error:
        intent = None
        setup.exports.settings_changed(None)
        st.warning(str(error))

    state = setup.execution_state
    snapshot = (
        intent,
        result.current,
        state.attempt_id if state else None,
        state.status if state else None,
    )
    saved = st.session_state.get(_PREVIEW)
    if saved is not None and saved[0] != snapshot:
        st.session_state.pop(_PREVIEW, None)
        saved = None
    busy = setup.exports.active
    if st.button("Preview coverage", disabled=intent is None or busy) and intent is not None:
        try:
            saved = (snapshot, setup.exports.preview(intent))
        except ExportRejected as error:
            st.session_state.pop(_PREVIEW, None)
            saved = None
            st.warning(str(error))
        else:
            st.session_state[_PREVIEW] = saved
    if saved is not None:
        _coverage(saved[1])

    st.subheader("Generate and Download")
    if saved is None:
        st.caption("Preview coverage before generating a report.")
    if busy:
        st.info("Report generation is active.")
    if (
        st.button("Generate Report", type="primary", disabled=saved is None or busy)
        and intent is not None
        and saved is not None
    ):
        progress = st.empty()

        def update_stage(stage: ExportStage) -> None:
            progress.info(_STAGES[stage])

        generated = setup.exports.generate(intent, expected=saved[1], on_stage=update_stage)
        progress.empty()
        st.session_state[_FAILURE] = (
            generated.message if generated.stage is ExportStage.FAILED else None
        )
        if generated.failure is ExportFailure.RESOURCE_LIMIT:
            st.session_state[_FAILURE] += (
                " Choose fewer detail entries or sections and preview again."
            )
    if failure := st.session_state.get(_FAILURE):
        st.error(failure)
    _downloads(setup)
