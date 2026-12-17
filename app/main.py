"""Streamlit composition and presentation for the Data Sources step."""

from functools import partial
from math import ceil
from os import environ
from uuid import uuid4

import polars as pl
import streamlit as st
from comparison_rules_ui import show_comparison_rules
from export_ui import show_export
from normalization_ui import show_normalization, show_preparation
from reconciliation_ui import show_clear_session, show_reconciliation
from workflow_navigation import EXPORT_TAB, workspace_key

from diffiq import __version__
from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.dataset import ColumnDescriptor, Diagnostic, ValueKind
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    OrderColumn,
    ResidualDuplicatePolicy,
    Retention,
    TiePolicy,
)
from diffiq.domain.keys import InvalidKeyPolicy, OriginalKeyDiagnostics, OriginalKeySide
from diffiq.domain.mapping import ColumnBinding, ColumnPair
from diffiq.domain.profiling import DatasetProfile, OriginalValue, original_value
from diffiq.domain.schema import (
    AmbiguousName,
    NameMatching,
    SchemaColumn,
    SchemaPolicy,
    TypeFinding,
)
from diffiq.infrastructure.reports.csv_report import CsvReportWriter
from diffiq.infrastructure.reports.excel_report import ExcelReportWriter
from diffiq.infrastructure.reports.html_report import HtmlReportWriter
from diffiq.infrastructure.reports.json_report import JsonReportWriter
from diffiq.infrastructure.reports.pdf_report import PdfReportWriter
from diffiq.infrastructure.session_resources import SessionResources
from diffiq.ingestion.delimited import inspect_delimited
from diffiq.ingestion.delimited_parser import parse_delimited
from diffiq.ingestion.excel import ArchiveLimits, inspect_excel
from diffiq.ingestion.excel_parser import parse_excel
from diffiq.services.comparison_setup import ComparisonSetup
from diffiq.services.dataset_ingestion import AttemptStatus, DatasetIngestion, ParsingSettings
from diffiq.services.dataset_profiling import (
    DEFAULT_PREVIEW_ROWS,
    DatasetProfiling,
    ProfileUnavailable,
    ProfilingLimits,
)
from diffiq.services.dataset_selection import (
    MIB,
    DatasetSelection,
    Selection,
    Side,
    SourceFormat,
    UploadLimits,
    Visibility,
)
from diffiq.services.duplicate_analysis import DeduplicationPreview
from diffiq.services.ingestion_contracts import (
    DelimitedSettings,
    DelimiterMethod,
    EffectiveDelimitedSettings,
    Encoding,
    ExcelErrorPolicy,
    ExcelSettings,
    FormulaMode,
    IngestionError,
)
from diffiq.services.key_analysis import (
    COMPOSITE_LIMIT,
    COMPOSITE_POOL,
    SINGLE_LIMIT,
    KeyLimits,
)
from diffiq.services.schema_comparison import SchemaLimits

_DELIMITERS = {
    "Automatic detection": None,
    "Comma": ",",
    "Tab": "\t",
    "Pipe": "|",
    "Semicolon": ";",
    "Single column": None,
    "Custom": "",
}
_VISIBILITY_LABELS = {
    Visibility.VISIBLE: "visible",
    Visibility.HIDDEN: "hidden",
    Visibility.VERY_HIDDEN: "very hidden",
}


def _session_selection() -> DatasetSelection:
    if "dataset_selection" not in st.session_state:
        owner = uuid4().hex
        upload = UploadLimits.model_validate(
            {
                field: environ[f"DIFFIQ_UPLOAD_{field.upper()}"]
                for field in UploadLimits.model_fields
                if f"DIFFIQ_UPLOAD_{field.upper()}" in environ
            }
        )
        archive = ArchiveLimits.model_validate(
            {
                field: environ[f"DIFFIQ_ARCHIVE_{field.upper()}"]
                for field in ArchiveLimits.model_fields
                if f"DIFFIQ_ARCHIVE_{field.upper()}" in environ
            }
        )
        resources = SessionResources(owner)
        st.session_state.dataset_selection = DatasetSelection(
            owner,
            resources,
            {
                SourceFormat.EXCEL: partial(inspect_excel, limits=archive),
                SourceFormat.DELIMITED: inspect_delimited,
            },
            upload,
        )
        st.session_state.dataset_ingestion = DatasetIngestion(
            owner,
            st.session_state.dataset_selection,
            resources,
            parse_delimited,
            partial(parse_excel, archive_limits=archive),
        )
        st.session_state.dataset_profiling = DatasetProfiling(
            st.session_state.dataset_selection,
            st.session_state.dataset_ingestion,
            ProfilingLimits.model_validate(
                {
                    field: environ[f"DIFFIQ_PROFILE_{field.upper()}"]
                    for field in ProfilingLimits.model_fields
                    if f"DIFFIQ_PROFILE_{field.upper()}" in environ
                }
            ),
        )
        st.session_state.comparison_setup = ComparisonSetup(
            owner,
            st.session_state.dataset_selection,
            st.session_state.dataset_ingestion,
            report_writers=(
                ExcelReportWriter(),
                CsvReportWriter(),
                JsonReportWriter(),
                PdfReportWriter(),
                HtmlReportWriter(),
            ),
            schema_limits=SchemaLimits.model_validate(
                {"work_bytes": environ.get("DIFFIQ_SCHEMA_WORK_BYTES", SchemaLimits().work_bytes)}
            ),
            key_limits=KeyLimits.model_validate(
                {
                    field: environ[f"DIFFIQ_KEY_{field.upper()}"]
                    for field in KeyLimits.model_fields
                    if f"DIFFIQ_KEY_{field.upper()}" in environ
                }
            ),
        )
    selection: DatasetSelection = st.session_state.dataset_selection
    return selection


def _worksheet_control(service: DatasetSelection, side: Side, selection: Selection) -> None:
    labels = {
        sheet.name: f"{sheet.name} ({_VISIBILITY_LABELS[sheet.visibility]})"
        for sheet in selection.worksheets
    }
    if len(labels) == 1:
        st.text(f"Worksheet automatically selected: {next(iter(labels.values()))}")
        return
    choice = st.selectbox(
        f"{side} worksheet",
        list(labels),
        index=None,
        placeholder="Choose a worksheet",
        format_func=labels.__getitem__,
        key=f"{side}_worksheet_{selection.revision}",
    )
    service.choose_worksheet(side, selection.revision, choice)


def _settings_controls(draft: ParsingSettings, side: Side, key: str) -> ParsingSettings:
    has_header = st.checkbox(
        f"{side} has a header", value=draft.header_row is not None, key=f"{key}_has_header"
    )
    header = st.number_input(
        f"{side} header row",
        min_value=1,
        value=draft.header_row or 1,
        step=1,
        disabled=not has_header,
        key=f"{key}_header",
    )
    footer = st.number_input(
        f"{side} footer rows to skip",
        min_value=0,
        value=draft.footer_rows,
        step=1,
        key=f"{key}_footer",
    )
    ignore_empty = st.checkbox(
        f"{side} ignore empty rows", value=draft.ignore_empty_rows, key=f"{key}_empty"
    )
    if isinstance(draft, ExcelSettings):
        formula_choices = {
            FormulaMode.CACHED_VALUES: "Cached values",
            FormulaMode.FORMULA_TEXT: "Formula text",
        }
        error_choices = {
            ExcelErrorPolicy.REJECT: "Reject errors",
            ExcelErrorPolicy.PRESERVE: "Preserve data-cell errors",
        }
        formula_mode = st.selectbox(
            f"{side} formula mode",
            list(formula_choices),
            index=list(formula_choices).index(draft.formula_mode),
            format_func=formula_choices.__getitem__,
            key=f"{key}_formula",
        )
        errors = st.selectbox(
            f"{side} Excel error policy",
            list(error_choices),
            index=list(error_choices).index(draft.errors),
            format_func=error_choices.__getitem__,
            key=f"{key}_errors",
        )
        return ExcelSettings(
            int(header) if has_header else None, int(footer), ignore_empty, formula_mode, errors
        )

    mode_names = list(_DELIMITERS)
    if draft.delimiter_method is DelimiterMethod.AUTOMATIC:
        current_mode = "Automatic detection"
    else:
        current_mode = next(
            (name for name in mode_names[1:-1] if _DELIMITERS[name] == draft.delimiter), "Custom"
        )
    mode = st.selectbox(
        f"{side} delimiter",
        mode_names,
        index=mode_names.index(current_mode),
        key=f"{key}_delimiter",
    )
    custom = st.text_input(
        f"{side} custom delimiter",
        value=draft.delimiter or "" if current_mode == "Custom" else "",
        max_chars=1,
        disabled=mode != "Custom",
        key=f"{key}_custom",
    )
    encodings = [None, *Encoding]
    encoding = st.selectbox(
        f"{side} encoding",
        encodings,
        index=encodings.index(draft.encoding),
        format_func=lambda item: "Automatic (BOM or UTF-8)" if item is None else item.value,
        key=f"{key}_encoding",
    )
    quoting = st.checkbox(
        f"{side} use quoting", value=draft.quote is not None, key=f"{key}_quoting"
    )
    quote = st.text_input(
        f"{side} quote character",
        value=draft.quote if draft.quote is not None else '"',
        max_chars=1,
        disabled=not quoting,
        key=f"{key}_quote",
    )
    escape = st.text_input(
        f"{side} escape character", value=draft.escape or "", max_chars=1, key=f"{key}_escape"
    )
    doubled = st.checkbox(
        f"{side} use doubled quotes",
        value=draft.double_quote,
        disabled=not quoting,
        key=f"{key}_doubled",
    )
    return DelimitedSettings(
        encoding=encoding,
        delimiter_method=DelimiterMethod.AUTOMATIC
        if mode == "Automatic detection"
        else DelimiterMethod.MANUAL,
        delimiter=custom if mode == "Custom" else _DELIMITERS[mode],
        quote=quote if quoting else None,
        escape=escape or None,
        double_quote=doubled if quoting else False,
        header_row=int(header) if has_header else None,
        footer_rows=int(footer),
        ignore_empty_rows=ignore_empty,
    )


def _diagnostic(item: Diagnostic, *, warning: bool = False) -> None:
    (st.warning if warning else st.error)(item.message)
    details = []
    if item.worksheet:
        details.append(f"Worksheet {item.worksheet}")
    if item.location:
        location = item.location
        if location.cell:
            details.append(f"Cell {location.cell}")
        elif location.worksheet_row:
            details.append(f"Worksheet row {location.worksheet_row}")
        if location.record:
            details.append(f"Record {location.record}")
        if location.line_start:
            lines = str(location.line_start)
            if location.line_end and location.line_end != location.line_start:
                lines += f"–{location.line_end}"
            details.append(f"Lines {lines}")
    if item.expected_fields is not None and item.actual_fields is not None:
        details.append(f"Expected {item.expected_fields} fields, found {item.actual_fields}")
    if details:
        st.text(" · ".join(details))


def _delimiter_name(delimiter: str | None) -> str:
    return (
        "Single column" if delimiter is None else ("Tab" if delimiter == "\t" else repr(delimiter))
    )


def _show_ingestion(service: DatasetIngestion, side: Side, selection: Selection) -> None:
    state = service.get(side)
    generation_key = f"{side}_settings_generation"
    generation = st.session_state.get(generation_key, 0)
    key = workspace_key(
        f"{side}_parse_{selection.revision}_{selection.worksheet_revision}_{generation}"
    )
    with st.expander(f"{side} parsing settings", expanded=True):
        draft = _settings_controls(state.draft, side, key)
    if draft != state.draft:
        service.set_draft(side, draft)
    state = service.get(side)
    if state.applied is None:
        st.info(
            "Ingestion pending. Automatic delimiter detection runs on ingest when selected."
            if isinstance(draft, DelimitedSettings)
            else "Ingestion pending."
        )
    elif state.has_unapplied_changes:
        st.warning("Unapplied settings. Apply them or discard the changes to proceed.")

    if state.dataset is not None:
        dataset = state.dataset
        st.success(f"Ingested {dataset.row_count:,} rows and {dataset.column_count:,} columns.")
        st.text(
            "Applied settings"
            if not state.has_unapplied_changes
            else "Last successful applied settings"
        )
        effective = dataset.effective_settings
        options = effective.requested
        header = (
            f"Header row {options.header_row}" if options.header_row is not None else "No header"
        )
        empty = "Ignore empty rows" if options.ignore_empty_rows else "Keep empty rows"
        st.text(f"{header} · Footer rows skipped {options.footer_rows} · {empty}")
        if isinstance(effective, EffectiveDelimitedSettings):
            method = (
                "Automatic" if effective.delimiter_method is DelimiterMethod.AUTOMATIC else "Manual"
            )
            detected = (
                _delimiter_name(effective.detected_delimiter)
                if effective.detection_reliable
                else "Inconclusive"
            )
            bom = f" · BOM {effective.byte_order_mark.value}" if effective.byte_order_mark else ""
            st.text(
                f"Encoding {effective.encoding.value}{bom} · {method} delimiter {_delimiter_name(effective.delimiter)} · Detected {detected}"
            )
            dialect = effective.requested
            quoting = (
                f"Quote {dialect.quote!r}, doubled quotes {'on' if dialect.double_quote else 'off'}"
                if dialect.quote is not None
                else "Quoting off"
            )
            st.text(
                f"{quoting} · Escape {dialect.escape!r}"
                if dialect.escape
                else f"{quoting} · No escape"
            )
        else:
            st.text(
                f"{'Cached values' if effective.requested.formula_mode is FormulaMode.CACHED_VALUES else 'Formula text'}"
                f" · {'Reject errors' if effective.requested.errors is ExcelErrorPolicy.REJECT else 'Preserve data-cell errors'}"
                f" · Workbook epoch {effective.evidence.epoch}"
            )
        for warning in dataset.warnings:
            _diagnostic(warning, warning=True)
    if state.attempt is not None and state.attempt.diagnostic is not None:
        st.text("Last applied settings failed to ingest.")
        _diagnostic(state.attempt.diagnostic)

    active = state.attempt is not None and state.attempt.status is AttemptStatus.PARSING
    if active:
        st.info("Ingestion in progress.")
        return
    try:
        if state.applied is None:
            if st.button("Ingest Data", key=f"{key}_ingest"):
                with st.spinner(f"Ingesting {side.value.lower()} data…"):
                    service.ingest(side)
                st.rerun()
            default = ExcelSettings() if isinstance(draft, ExcelSettings) else DelimitedSettings()
            can_discard = draft != default
        else:
            can_discard = state.has_unapplied_changes
            if can_discard:
                if st.button("Apply & Re-ingest", key=f"{key}_apply"):
                    with st.spinner(f"Ingesting {side.value.lower()} data…"):
                        service.apply_and_reingest(side)
                    st.rerun()
            elif state.attempt is not None and state.attempt.status is AttemptStatus.FAILED:
                if st.button("Retry ingestion", key=f"{key}_retry"):
                    with st.spinner(f"Ingesting {side.value.lower()} data…"):
                        service.retry(side)
                    st.rerun()
        if can_discard and st.button("Discard changes", key=f"{key}_discard"):
            service.discard_draft(side)
            st.session_state[generation_key] = generation + 1
            st.rerun()
    except IngestionError as error:
        _diagnostic(error.diagnostic)


def _column_label(column: ColumnDescriptor) -> str:
    return f"{column.position}. {_bounded_label(column.label)}"


def _bounded_label(label: str, limit: int = 256) -> str:
    return label if len(label) <= limit else f"{label[:limit]}… [display shortened]"


def _show_original(value: OriginalValue | None) -> str:
    if value is None:
        return "NULL"
    if value.kind in (ValueKind.TEXT, ValueKind.FORMULA_TEXT):
        return repr(value.value)
    if value.kind is ValueKind.EXCEL_ERROR:
        return f"Excel error: {value.value}"
    if value.kind is ValueKind.BOOLEAN:
        return "TRUE" if value.value else "FALSE"
    return str(value.value)


def _preview_location(row: dict[str, int]) -> str:
    if "worksheet_row" in row:
        return f"Worksheet row {row['worksheet_row']}"
    start, end = row["line_start"], row["line_end"]
    return f"Line {start}" if start == end else f"Lines {start}–{end}"


def _stat(value: int | float | None, *, percentage: bool = False) -> str:
    if value is None:
        return "N/A"
    return f"{value:.2f}%" if percentage else str(value)


def _show_profile(profile: DatasetProfile) -> None:
    st.text(f"Excess duplicate records: {profile.duplicate_count:,}")
    st.text(f"Records with Excel errors: {profile.error_row_count:,}")
    rows = []
    for column in profile.columns:
        inferred = column.inferred
        dtype = inferred.kind.value if inferred.kind else "Mixed" if inferred.mixed else "N/A"
        eligible = profile.row_count - column.null_count - column.error_count
        bounds_missing = (
            "Unavailable"
            if not eligible or inferred.kind in (ValueKind.DATE, ValueKind.DATETIME, ValueKind.TIME)
            else "Not applicable"
        )
        length_missing = "Not applicable" if eligible else "Unavailable"
        rows.append(
            {
                "Column": _column_label(column.column),
                "Inferred type": dtype,
                "Nulls": column.null_count,
                "Null %": _stat(column.null_percentage, percentage=True),
                "Excel errors": column.error_count,
                "Excel error %": _stat(column.error_percentage, percentage=True),
                "Distinct": column.distinct_count,
                "Distinct %": _stat(column.distinct_percentage, percentage=True),
                "Minimum": _bounded_label(_show_original(column.minimum))
                if column.minimum
                else bounds_missing,
                "Maximum": _bounded_label(_show_original(column.maximum))
                if column.maximum
                else bounds_missing,
                "Shortest string": str(column.shortest)
                if column.shortest is not None
                else length_missing,
                "Longest string": str(column.longest)
                if column.longest is not None
                else length_missing,
                "Examples": _bounded_label(", ".join(map(_show_original, column.samples)), 512),
            }
        )
    st.dataframe(pl.DataFrame(rows), hide_index=True)


def _show_preview(profiling: DatasetProfiling, side: Side) -> None:
    with st.expander(f"{side} dataset preview", expanded=True):
        rows = st.number_input(
            f"{side} preview records",
            min_value=1,
            max_value=profiling.limits.preview_rows,
            value=DEFAULT_PREVIEW_ROWS,
            key=f"{side}_preview_rows",
        )
        try:
            preview = profiling.preview(side, rows)
        except ProfileUnavailable as error:
            st.info(str(error))
            return
        dataset = preview.dataset
        identity = dataset.identity
        st.text(
            f"{identity.original_filename} · {identity.source_format} · "
            f"{identity.size_bytes:,} bytes"
        )
        if identity.worksheet is not None:
            st.text(f"Worksheet: {_bounded_label(identity.worksheet)}")
        st.text(f"{dataset.row_count:,} records · {dataset.column_count:,} columns")
        if preview.limited:
            st.warning("The preview payload limit reduced the number of visible records.")
        st.caption(f"Showing {preview.values.height:,} of {dataset.row_count:,} records")
        data: dict[str, list[str]] = {
            "Original location": [
                _preview_location(row) for row in preview.lineage.iter_rows(named=True)
            ]
        }
        for column in dataset.columns:
            data[_column_label(column)] = [
                _show_original(original_value(value))
                for value in preview.values[column.internal_id]
            ]
        st.dataframe(pl.DataFrame(data, schema=dict.fromkeys(data, pl.String)), hide_index=True)
        if not dataset.row_count:
            st.info("This dataset has column headers and zero records.")

    state = profiling.get(side)
    with st.expander(
        f"{side} detailed profiling",
        expanded=state.profile is not None or state.diagnostic is not None,
    ):
        if state.profile is None and st.button(
            "Run detailed profiling", key=f"{side}_run_profile", disabled=state.busy
        ):
            try:
                with st.spinner(f"Profiling {side.value.lower()} data…"):
                    state = profiling.run(side, version=identity.version)
            except ProfileUnavailable as error:
                st.info(str(error))
        if state.diagnostic is not None:
            _diagnostic(state.diagnostic)
        if state.profile is not None and state.profile.version == identity.version:
            _show_profile(state.profile)


def _panel(
    service: DatasetSelection, ingestion: DatasetIngestion, profiling: DatasetProfiling, side: Side
) -> None:
    st.subheader(side.value)
    source_format = st.selectbox(
        f"{side} type", list(SourceFormat), index=0, key=workspace_key(f"{side}_type")
    )
    assert source_format is not None
    uploaded = st.file_uploader(
        f"{side} file",
        key=workspace_key(f"{side}_upload"),
        help="Excel: .xlsx. Delimited text: .csv, .tsv, .txt, .psv, .dat, .tab.",
        max_upload_size=max(1, ceil(service.limits.per_file_bytes / MIB)),
    )
    token_key = f"{side}_submitted_upload"
    previous = st.session_state.get(token_key)
    if uploaded is None:
        if previous is not None:
            service.remove(side)
            st.session_state[token_key] = None
    else:
        token = (uploaded.file_id, source_format)
        if token != previous:
            try:
                content = uploaded.getvalue()
            except (OSError, ValueError):
                content = None
            service.submit(side, source_format, uploaded.name, content)
            st.session_state[token_key] = token

    selection = service.get(side)
    if selection.upload is not None:
        meta = selection.upload
        st.text(f"{meta.filename} · {meta.source_format} · {meta.size_bytes:,} bytes")
        if meta.source_format is SourceFormat.EXCEL:
            _worksheet_control(service, side, selection)
    selection = service.get(side)
    if selection.error is not None:
        st.error(selection.error)
    elif selection.ready:
        st.success("Selection ready.")
        _show_ingestion(ingestion, side, selection)
        if ingestion.get(side).dataset is not None:
            _show_preview(profiling, side)
    elif selection.upload is not None:
        st.info("Choose a worksheet to complete this selection.")
    else:
        st.info(f"Select a {side.value.lower()} file.")


def _show_readiness(service: DatasetSelection, ingestion: DatasetIngestion) -> None:
    source, target = (service.get(side) for side in Side)
    if ingestion.ready:
        st.success("Both datasets are ingested and ready for the next step.")
    elif service.ready:
        st.info("Ingest both datasets and apply or discard any pending settings to proceed.")
    elif source.error or target.error:
        st.warning("Correct the invalid selection before both files can be ready.")
    elif source.upload is None and target.upload is None:
        st.info("No files selected.")
    elif source.upload is None:
        st.info("Source file missing.")
    elif target.upload is None:
        st.info("Target file missing.")
    else:
        st.info("Worksheet selection pending.")


_MODE_LABELS = {
    ComparisonMode.KEY_BASED: "Key-based",
    ComparisonMode.ROW_POSITION: "Row position",
    ComparisonMode.KEYLESS: "Keyless multiset",
}
_MODE_GUIDANCE = {
    ComparisonMode.KEY_BASED: (
        "Match exact normalized values of a single or composite key regardless of row order. "
        "Compare mapped values for established pairs."
    ),
    ComparisonMode.ROW_POSITION: (
        "Pair records by eligible ingested position. Report any trailing records on their own side."
    ),
    ComparisonMode.KEYLESS: (
        "Match occurrences of equal mapped value combinations regardless of order, preserving "
        "duplicate counts. Report surplus occurrences by side. This mode provides occurrence "
        "counts without ordinary record pairs or cell-level mismatch attribution."
    ),
}
_MODE_WIDGET = "comparison_mode"


def _select_mode(setup: ComparisonSetup) -> None:
    setup.set_mode(st.session_state[_MODE_WIDGET])


def _select_schema_policy(setup: ComparisonSetup) -> None:
    setup.set_schema(policy=st.session_state["schema_policy"])


def _select_schema_names(setup: ComparisonSetup) -> None:
    setup.set_schema(name_matching=st.session_state["schema_names"])


def _inferred_label(column: SchemaColumn) -> str:
    evidence = column.inferred
    if evidence.mixed:
        return "Mixed"
    return evidence.kind.value if evidence.kind is not None else "Unavailable"


def _show_schema(setup: ComparisonSetup) -> None:
    st.subheader("Schema comparison")
    schema = setup.settings.schema
    if st.session_state.get("schema_policy") != schema.policy:
        st.session_state["schema_policy"] = schema.policy
    if st.session_state.get("schema_names") != schema.name_matching:
        st.session_state["schema_names"] = schema.name_matching
    policy, names = st.columns(2)
    with policy:
        st.radio(
            "Schema policy",
            list(SchemaPolicy),
            key="schema_policy",
            on_change=_select_schema_policy,
            args=(setup,),
        )
    with names:
        st.radio(
            "Column-name matching",
            list(NameMatching),
            key="schema_names",
            on_change=_select_schema_names,
            args=(setup,),
        )
    state = setup.schema.current()
    if state.basis is None:
        st.text("Ingest both datasets to compare their schemas.")
        return
    if state.report is None and state.diagnostic is None and not state.busy:
        with st.spinner("Comparing the ingested schemas…"):
            state = setup.schema.refresh()
    if state.diagnostic is not None and st.button("Retry schema comparison"):
        state = setup.schema.refresh(retry=True)
    if state.diagnostic is not None:
        _diagnostic(state.diagnostic)
    if state.report is None:
        if state.busy:
            st.text("Schema comparison in progress.")
        return
    report = state.report
    st.text(f"Source columns: {len(report.source)} · Target columns: {len(report.target)}")
    for side, columns, side_only in (
        (Side.SOURCE, report.source, report.source_only),
        (Side.TARGET, report.target, report.target_only),
    ):
        with st.expander(f"{side} schema", expanded=True):
            st.dataframe(
                pl.DataFrame(
                    [
                        {
                            "Position": column.descriptor.position,
                            "Column": _bounded_label(column.descriptor.label),
                            "Name origin": "Generated"
                            if column.descriptor.generated
                            else "Original",
                            "Inferred type": _inferred_label(column),
                        }
                        for column in columns
                    ]
                ),
                hide_index=True,
            )
            st.text(f"{side}-only columns: {len(side_only)}")
            for column in side_only:
                st.text(_column_label(column.descriptor))

    with st.expander("Name and type findings", expanded=True):
        st.text(f"Common-name candidates: {len(report.common)}")
        if report.common:
            st.dataframe(
                pl.DataFrame(
                    [
                        {
                            "Source": _column_label(item.source.descriptor),
                            "Target": _column_label(item.target.descriptor),
                            "Source type": _inferred_label(item.source),
                            "Target type": _inferred_label(item.target),
                            "Type finding": item.type_finding.value,
                        }
                        for item in report.common
                    ]
                ),
                hide_index=True,
            )
        st.text(f"Ambiguous name groups: {len(report.ambiguous)}")
        for group in report.ambiguous:
            for side, members in ((Side.SOURCE, group.source), (Side.TARGET, group.target)):
                if members:
                    notes = ", ".join(AmbiguousName.issues(members)) or "Unresolved counterpart"
                    st.text(
                        f"{side} · {notes} · "
                        + ", ".join(_column_label(item.descriptor) for item in members)
                    )
        if report.order_differs:
            st.text("Common columns appear in a different order. This finding is informational.")
        if any(item.type_finding is TypeFinding.DIFFERENT for item in report.common):
            st.warning(
                "Inferred types differ for some candidates. Review type compatibility when configuring mappings."
            )
            st.text("Conversion checks are unavailable until comparison types are configured.")
        st.text("Name candidates require mapping review. Inferred type findings are informational.")


def _binding_label(binding: ColumnBinding) -> str:
    return f"{binding.position}. {_bounded_label(binding.label)}"


def _pair_label(pair: ColumnPair) -> str:
    return f"{_binding_label(pair.source)} → {_binding_label(pair.target)}"


def _show_mapping(setup: ComparisonSetup) -> None:
    st.subheader("Column mapping")
    report = setup.mapping()
    settings = setup.settings.mapping
    if report is None:
        st.text("Current schema evidence is required before editing mappings.")
        if settings.mapped or settings.excluded:
            st.text("Saved mappings and exclusions are awaiting revalidation.")
        return
    st.text(f"Ordinary comparison pairs: {report.ordinary_count}")
    if report.unresolved:
        st.text(f"Unresolved structural columns: {len(report.unresolved)}")
    if report.unmapped:
        with st.expander(f"Unmapped columns ({len(report.unmapped)})"):
            for side, column in report.unmapped:
                st.text(f"{side} · {_binding_label(column)}")
    if report.invalid or report.invalid_exclusions:
        st.warning(
            "Saved bindings need review. Rebind a stale mapping or remove it and any stale exclusions."
        )
    saved = tuple(item.pair for item in settings.mapped)
    free_suggestions = tuple(
        pair
        for pair in report.suggestions
        if not any(pair.source == item.source or pair.target == item.target for item in saved)
        and (Side.SOURCE, pair.source) not in settings.excluded
        and (Side.TARGET, pair.target) not in settings.excluded
    )
    if free_suggestions:
        suggestion = st.selectbox(
            "Suggested mapping",
            free_suggestions,
            format_func=_pair_label,
            index=None,
            key="mapping_suggestion",
        )
        if (
            st.button("Accept suggested mapping", disabled=suggestion is None)
            and suggestion is not None
        ):
            try:
                setup.save_mapping(suggestion)
                st.rerun()
            except ValueError as error:
                st.error(str(error))
    else:
        st.text("No available name-based mapping suggestions.")

    if settings.mapped:
        type_findings = dict(report.type_findings)
        schema = setup.schema.current().report
        source_types = (
            {item.descriptor.internal_id: _inferred_label(item) for item in schema.source}
            if schema
            else {}
        )
        target_types = (
            {item.descriptor.internal_id: _inferred_label(item) for item in schema.target}
            if schema
            else {}
        )
        for item in settings.mapped:
            pair = item.pair
            scope = "Ordinary comparison" if item.compare else "Excluded from ordinary comparison"
            if pair in setup.settings.key.pairs:
                key_role = (
                    "Reconciliation key"
                    if setup.settings.mode is ComparisonMode.KEY_BASED
                    else "Dormant key"
                )
                scope = f"{scope} · {key_role}"
            finding = type_findings.get(pair)
            if finding is None:
                st.text(f"{_pair_label(pair)} · Stale or invalid")
            else:
                st.text(
                    f"{_pair_label(pair)} · {scope} · "
                    f"{source_types[pair.source.internal_id]} / {target_types[pair.target.internal_id]}"
                )
                if finding is TypeFinding.DIFFERENT:
                    st.warning(
                        "Inferred types differ. Conversion compatibility awaits explicit comparison types and preparation."
                    )
    editing = st.selectbox(
        "Mapping to edit",
        (None, *saved),
        format_func=lambda item: "Create a mapping" if item is None else _pair_label(item),
        key="edit_mapping",
    )
    token = str(hash((editing, report.source, report.target)))
    with st.form(f"edit_pair_{token}"):
        source, target = st.columns(2)
        with source:
            left = st.selectbox(
                "Source column",
                report.source,
                index=report.source.index(editing.source)
                if editing and editing.source in report.source
                else None,
                format_func=_binding_label,
            )
        with target:
            right = st.selectbox(
                "Target column",
                report.target,
                index=report.target.index(editing.target)
                if editing and editing.target in report.target
                else None,
                format_func=_binding_label,
            )
        current = next((item for item in settings.mapped if item.pair == editing), None)
        enabled = st.checkbox(
            "Include in ordinary comparison", value=current.compare if current else True
        )
        submit = st.form_submit_button("Save mapping")
    if submit:
        try:
            if left is None or right is None:
                raise ValueError("Choose one source column and one target column.")
            setup.save_mapping(ColumnPair(left, right), compare=enabled, replacing=editing)
            st.rerun()
        except ValueError as error:
            st.error(str(error))
    if editing is not None and st.button("Remove mapping"):
        setup.remove_mapping(editing)
        st.rerun()

    def exclusion_label(item: tuple[Side, ColumnBinding]) -> str:
        return f"{item[0]} · {_binding_label(item[1])}"

    st.markdown("**Unmatched column exclusions**")
    with st.form("exclude_unmatched_column"):
        available = st.selectbox(
            "Unmatched column",
            report.unmapped,
            format_func=exclusion_label,
            index=None,
        )
        submit_exclusion = st.form_submit_button("Exclude unmatched column")
    if submit_exclusion:
        try:
            if available is None:
                raise ValueError("Choose an unmatched column to exclude.")
            setup.exclude_column(*available)
            st.rerun()
        except ValueError as error:
            st.error(str(error))
    if settings.excluded:
        saved_exclusion = st.selectbox(
            "Saved unmatched exclusion", settings.excluded, format_func=exclusion_label, index=None
        )
        if (
            st.button("Remove unmatched exclusion", disabled=saved_exclusion is None)
            and saved_exclusion is not None
        ):
            setup.exclude_column(*saved_exclusion, exclude=False)
            st.rerun()


def _show_key_counts(result: OriginalKeyDiagnostics) -> None:
    def side_values(side: OriginalKeySide) -> list[str]:
        return [
            str(side.total),
            str(side.null_bearing),
            str(side.excel_error_bearing),
            str(side.invalid),
            str(side.eligible),
            str(side.distinct),
            _stat(side.distinct_percentage, percentage=True),
            str(side.singletons),
            _stat(side.singleton_percentage, percentage=True),
            str(side.duplicate_groups),
            str(side.duplicate_records),
            str(side.excess),
        ]

    st.dataframe(
        pl.DataFrame(
            {
                "Original key measure": [
                    "Total ingested records",
                    "Null-bearing key records",
                    "Excel-error-bearing key records (EXCEL_CELL_ERROR)",
                    "Invalid original key records",
                    "Eligible original key records",
                    "Distinct eligible keys",
                    "Distinct-to-record ratio",
                    "Singleton-key records",
                    "Singleton record percentage",
                    "Duplicate-key groups",
                    "Records affected by duplicate keys",
                    "Excess duplicate-key occurrences",
                ],
                "Source": side_values(result.source),
                "Target": side_values(result.target),
            }
        ),
        hide_index=True,
    )
    st.text(
        f"Common distinct keys: {result.common} · Source-only distinct keys: {result.source_only} "
        f"· Target-only distinct keys: {result.target_only}"
    )


def _show_keys(setup: ComparisonSetup) -> None:
    st.subheader("Reconciliation keys")
    settings = setup.settings.key
    if setup.settings.mode is not ComparisonMode.KEY_BASED:
        st.text("Saved reconciliation keys are dormant in this mode.")
        return
    report = setup.mapping()
    available = tuple(item.pair for item in report.valid) if report else ()
    if any(pair not in available for pair in settings.pairs):
        st.warning("Some saved key pairs need review after a mapping or input change.")
        for pair in settings.pairs:
            st.text(_pair_label(pair))
    token = str(hash((available, settings)))
    with st.form(f"select_key_{token}"):
        selected = st.multiselect(
            "Key pairs in component order",
            available,
            format_func=_pair_label,
            default=[pair for pair in settings.pairs if pair in available],
        )
        policy = st.selectbox(
            "Invalid-key policy",
            list(InvalidKeyPolicy),
            index=list(InvalidKeyPolicy).index(settings.invalid_policy),
        )
        save = st.form_submit_button("Save key configuration")
    if save and policy is not None:
        try:
            setup.set_keys(tuple(selected), invalid_policy=policy)
            st.rerun()
        except ValueError as error:
            st.error(str(error))
    st.text(
        "Original key diagnostics use ingested values. Prepared-key validation remains pending."
    )
    if settings.pairs:
        st.text("Selected key order · " + " / ".join(map(_pair_label, settings.pairs)))
    for recommend, button in (
        (False, "Analyze selected original key"),
        (True, "Find key recommendations"),
    ):
        enabled = (
            bool(available)
            if recommend
            else bool(settings.pairs) and set(settings.pairs) <= set(available)
        )
        study = setup.keys.current(recommend=recommend)
        if st.button(button, disabled=not enabled):
            try:
                with st.spinner("Analyzing original key tuples…"):
                    study = setup.keys.run(recommend=recommend)
            except ValueError as error:
                st.error(str(error))
        if study is None:
            continue
        if study.diagnostic is not None:
            _diagnostic(study.diagnostic)
        elif recommend:
            singles = sum(len(candidate.pairs) == 1 for candidate in study.candidates)
            st.text(
                f"Evaluated {singles} of {study.available_pairs} single-column candidates and "
                f"{len(study.candidates) - singles} two-column candidates. "
                f"Search limits: {SINGLE_LIMIT} singles and {COMPOSITE_LIMIT} pairs from the first {COMPOSITE_POOL} mappings."
            )
            candidate = st.selectbox(
                "Recommended key",
                study.candidates,
                index=None,
                format_func=lambda item: " / ".join(map(_pair_label, item.pairs)),
            )
            if candidate is not None:
                st.text(
                    "Type evidence · " + " / ".join(item.value for item in candidate.type_findings)
                )
                _show_key_counts(candidate.diagnostics)
                if st.button("Apply recommended key"):
                    try:
                        setup.set_keys(candidate.pairs, invalid_policy=settings.invalid_policy)
                        st.rerun()
                    except ValueError as error:
                        st.error(str(error))
        else:
            _show_key_counts(study.candidates[0].diagnostics)


def _deduplication_editor(setup: ComparisonSetup, side: Side) -> None:
    choices = setup.duplicates.choices(side)
    if not choices:
        st.caption("Ingest this dataset to configure deduplication.")
        return
    prefix = f"duplicate_{side.value}_{choices[0].version}"
    if st.button("Analyze original duplicates", key=f"{prefix}_analyze"):
        try:
            setup.duplicates.analyze_original(side)
        except ValueError as error:
            st.error(str(error))
    study = setup.duplicates.original(side)
    if study is not None:
        if study.diagnostic is not None:
            _diagnostic(study.diagnostic)
        if study.counts is not None:
            counts = study.counts
            st.text(
                f"Original exact duplicate groups {counts.duplicate_groups:,} · "
                f"Affected records {counts.duplicate_records:,} · Excess {counts.excess:,}"
            )
            st.text(f"Original records with typed Excel errors {counts.excel_error_records:,}")

    saved = setup.settings.duplicates.for_side(side)
    enabled = st.checkbox("Enable deduplication", value=saved.enabled, key=f"{prefix}_enabled")
    config = DeduplicationConfig(
        enabled, saved.basis, saved.key, saved.retention, saved.order, saved.tie
    )
    if enabled:
        config = _deduplication_controls(choices, config, prefix)
    if st.button("Apply deduplication settings", key=f"{prefix}_apply", disabled=config == saved):
        try:
            setup.set_deduplication(side, config)
            st.rerun()
        except ValueError as error:
            st.error(str(error))
    if config != saved:
        st.caption("Apply your settings to preview these choices.")
    if st.button("Preview deduplication", key=f"{prefix}_preview", disabled=config != saved):
        try:
            setup.duplicates.preview(side)
        except ValueError as error:
            st.error(str(error))
    preview = setup.duplicates.current_preview(side)
    if preview is not None and config == saved:
        _show_deduplication_preview(preview, prefix)


def _show_deduplication_preview(preview: DeduplicationPreview, prefix: str) -> None:
    if preview.diagnostic is not None:
        _diagnostic(preview.diagnostic)
    if preview.prepared is not None:
        if preview.key_collisions:
            st.warning(f"Normalization-induced deduplication key groups {preview.key_collisions:,}")
        with st.expander("Working operands and conversion diagnostics"):
            show_preparation(preview.prepared, f"{prefix}_prepared_{preview.basis.revision}")
    audit = preview.audit
    if audit is None:
        return
    st.caption("Preparation preview · original lineage and prospective deduplication")
    if audit.blocked:
        st.error("Deduplication preparation is blocked. Review the audit reasons below.")
    else:
        st.text(f"Prospective retained {audit.retained:,} · Removed {audit.removed:,}")
    if audit.unresolved_groups:
        st.warning(f"Unresolved deduplication groups {audit.unresolved_groups:,}")
    if not audit.row_count:
        return
    size = 25
    page = st.number_input(
        "Deduplication audit page",
        min_value=1,
        max_value=ceil(audit.row_count / size),
        value=1,
        key=f"{prefix}_audit_{preview.basis.revision}",
    )
    offset = (page - 1) * size
    rows = audit.page(offset, size)
    strategy = audit.config.retention.value if audit.config.enabled else "Disabled"
    st.caption(f"Strategy · {strategy}. Group numbers reference original ingested positions.")
    operands = audit.operand_page(offset, size)
    if operands is None:
        st.caption(
            "Original operands exceed this page’s display budget. Use the original record references below."
        )
    elif operands.width:
        labels = {
            item.internal_id: _binding_label(item)
            for item in (*audit.config.key, *(item.column for item in audit.config.order))
        }
        rows = rows.hstack(
            [
                pl.Series(
                    labels[series.name], [_show_original(original_value(value)) for value in series]
                )
                for series in operands
            ]
        )
    st.dataframe(rows, hide_index=True, width="stretch")


def _deduplication_controls(
    choices: tuple[ColumnBinding, ...], config: DeduplicationConfig, prefix: str
) -> DeduplicationConfig:
    basis = st.selectbox(
        "Duplicate basis",
        list(DuplicateBasis),
        index=list(DuplicateBasis).index(config.basis),
        key=f"{prefix}_basis",
    )
    keys = config.key
    if basis is DuplicateBasis.KEY:
        keys = tuple(
            st.multiselect(
                "Deduplication key columns",
                choices,
                default=[column for column in keys if column in choices],
                format_func=_binding_label,
                key=f"{prefix}_keys",
            )
        )
    retention = st.selectbox(
        "Retention",
        list(Retention),
        index=list(Retention).index(config.retention),
        key=f"{prefix}_retention",
    )
    order, tie = config.order, config.tie
    if retention is Retention.ORDERED:
        saved_order = {item.column: item for item in order}
        selected = st.multiselect(
            "Ordering columns in precedence order",
            choices,
            default=[column for column in saved_order if column in choices],
            format_func=_binding_label,
            key=f"{prefix}_order",
        )
        order = tuple(
            _deduplication_order(column, saved_order.get(column, OrderColumn(column)), prefix)
            for column in selected
        )
        tie = st.selectbox(
            "Ordering ties", list(TiePolicy), index=list(TiePolicy).index(tie), key=f"{prefix}_ties"
        )
    return DeduplicationConfig(
        True, basis or config.basis, keys, retention or config.retention, order, tie or config.tie
    )


def _deduplication_order(column: ColumnBinding, saved: OrderColumn, prefix: str) -> OrderColumn:
    label = _binding_label(column)
    key = f"{prefix}_{column.internal_id}"
    direction, nulls = st.columns(2)
    descending = direction.selectbox(
        f"Direction for {label}",
        [False, True],
        index=int(saved.descending),
        key=f"{key}_direction",
        format_func=lambda value: (
            "Descending (latest/highest)" if value else "Ascending (earliest/lowest)"
        ),
    )
    nulls_last = nulls.selectbox(
        f"Null order for {label}",
        [True, False],
        index=int(not saved.nulls_last),
        key=f"{key}_nulls",
        format_func=lambda value: "NULLS LAST" if value else "NULLS FIRST",
    )
    return OrderColumn(column, descending, nulls_last)


def _show_duplicates(setup: ComparisonSetup) -> None:
    st.subheader("Duplicate handling")
    settings = setup.settings
    if settings.mode is ComparisonMode.KEY_BASED:
        residual = st.selectbox(
            "Remaining duplicate reconciliation keys",
            list(ResidualDuplicatePolicy),
            index=list(ResidualDuplicatePolicy).index(settings.duplicates.residual),
            help="Applied during reconciliation when execution is available.",
        )
        if residual is not None and residual is not settings.duplicates.residual:
            setup.set_residual_duplicate_policy(residual)
    for side, column in zip(Side, st.columns(2), strict=True):
        with column:
            st.markdown(f"**{side.value.title()} deduplication**")
            _deduplication_editor(setup, side)


def _show_comparison_setup(setup: ComparisonSetup, *, show_schema: bool) -> None:
    mode = setup.settings.mode
    if st.session_state.get(_MODE_WIDGET) != mode:
        st.session_state[_MODE_WIDGET] = mode
    st.radio(
        "Comparison mode",
        list(ComparisonMode),
        format_func=_MODE_LABELS.__getitem__,
        key=_MODE_WIDGET,
        on_change=_select_mode,
        args=(setup,),
    )
    st.text(_MODE_GUIDANCE[mode])
    if mode is ComparisonMode.ROW_POSITION:
        st.warning("Deduplication or other preprocessing can shift the positions used for pairing.")
    elif mode is ComparisonMode.KEYLESS:
        st.text(
            "Keyless comparison requires null-to-null equality and disallows numeric and temporal tolerances."
        )
    if show_schema:
        _show_schema(setup)
        _show_mapping(setup)
        _show_keys(setup)
        show_normalization(setup)
        _show_duplicates(setup)
        show_comparison_rules(setup)
    assessment = setup.assess()
    st.text(f"Comparison readiness: {assessment.status.value}")
    for check in assessment.checks:
        st.text(f"{check.status.value} · {check.message}")


def main() -> None:
    """Render the independent source and target selection panels."""
    st.set_page_config(page_title="DiffIQ", layout="wide")
    st.title("DiffIQ")
    st.subheader("Compare. Validate. Reconcile.")
    st.caption(f"Version {__version__}")
    service = _session_selection()
    ingestion: DatasetIngestion = st.session_state.dataset_ingestion
    profiling: DatasetProfiling = st.session_state.dataset_profiling
    setup: ComparisonSetup = st.session_state.comparison_setup
    if setup.execution_active:
        st.info("Reconciliation is active. Input changes and clearing are unavailable.")
        state = setup.execution_state
        if state is not None:
            st.text(f"Execution stage: {state.stage.value.replace('_', ' ')}")
        return
    data_sources, comparison_setup, reconciliation, reporting = st.tabs(
        ["Data Sources", "Comparison Setup", "Reconciliation", EXPORT_TAB],
        key=workspace_key("workflow_step"),
        on_change="rerun",
    )
    with data_sources:
        st.header("Data Sources")
        st.info(
            "Hosted files are processed on the application server. For confidential data, "
            "use a trusted local deployment. Uploads and results are scoped to your "
            "session. Handle any downloaded reports as sensitive data."
        )
        for side, column in zip(Side, st.columns(2), strict=True):
            with column:
                _panel(service, ingestion, profiling, side)
        _show_readiness(service, ingestion)
    with comparison_setup:
        _show_comparison_setup(setup, show_schema=bool(comparison_setup.open))
    with reconciliation:
        if reconciliation.open:
            show_reconciliation(setup)
            show_clear_session(setup)
    with reporting:
        if reporting.open:
            show_export(setup)
            show_clear_session(setup)


if __name__ == "__main__":
    main()
