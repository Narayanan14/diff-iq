"""Streamlit composition and presentation for the Data Sources step."""

from functools import partial
from math import ceil
from os import environ
from uuid import uuid4

import streamlit as st

from diffiq import __version__
from diffiq.infrastructure.session_resources import SessionResources
from diffiq.ingestion.delimited import inspect_delimited
from diffiq.ingestion.excel import ArchiveLimits, inspect_excel
from diffiq.services.dataset_selection import (
    MIB,
    DatasetSelection,
    Selection,
    Side,
    SourceFormat,
    UploadLimits,
    Visibility,
)

_DELIMITERS = {
    "Automatic detection": None,
    "Comma": ",",
    "Tab": "\t",
    "Pipe": "|",
    "Semicolon": ";",
    "Custom": None,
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
        st.session_state.dataset_selection = DatasetSelection(
            owner,
            SessionResources(owner),
            {
                SourceFormat.EXCEL: partial(inspect_excel, limits=archive),
                SourceFormat.DELIMITED: inspect_delimited,
            },
            upload,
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


def _delimiter_control(service: DatasetSelection, side: Side, selection: Selection) -> None:
    mode = st.selectbox(
        f"{side} delimiter draft",
        list(_DELIMITERS),
        key=f"{side}_delimiter_{selection.revision}",
        help="Delimiter detection and parsing take place during ingestion.",
    )
    delimiter: str | None
    if mode == "Custom":
        delimiter = st.text_input(
            f"{side} custom delimiter",
            max_chars=1,
            key=f"{side}_custom_{selection.revision}",
        )
    else:
        delimiter = _DELIMITERS[mode]
    service.set_delimiter(side, selection.revision, delimiter)


def _panel(service: DatasetSelection, side: Side) -> None:
    st.subheader(side.value)
    source_format = st.selectbox(f"{side} type", list(SourceFormat), index=0, key=f"{side}_type")
    assert source_format is not None
    uploaded = st.file_uploader(
        f"{side} file",
        key=f"{side}_upload",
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
        else:
            _delimiter_control(service, side, selection)
    selection = service.get(side)
    if selection.error is not None:
        st.error(selection.error)
    elif selection.ready:
        st.success("Selection ready.")
    elif selection.upload is not None:
        st.info("Choose a worksheet to complete this selection.")
    else:
        st.info(f"Select a {side.value.lower()} file.")


def _show_readiness(service: DatasetSelection) -> None:
    source, target = (service.get(side) for side in Side)
    if service.ready:
        st.success("Both selections are ready. Ingestion controls are not yet available.")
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


def main() -> None:
    """Render the independent source and target selection panels."""
    st.set_page_config(page_title="DiffIQ", layout="wide")
    st.title("DiffIQ")
    st.subheader("Compare. Validate. Reconcile.")
    st.caption(f"Version {__version__}")
    st.header("Data Sources")
    st.info(
        "Hosted files are processed on the application server. For confidential data, "
        "use a trusted local deployment. Uploads and future results are scoped to your "
        "session. Handle any downloaded reports as sensitive data."
    )
    service = _session_selection()
    for side, column in zip(Side, st.columns(2), strict=True):
        with column:
            _panel(service, side)
    _show_readiness(service)


if __name__ == "__main__":
    main()
