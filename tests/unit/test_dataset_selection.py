"""R01-AC-001–007 selection boundary checks."""

import hashlib
from collections.abc import Callable
from itertools import product

import pytest

from diffiq.infrastructure.session_resources import SessionResources
from diffiq.ingestion.delimited import inspect_delimited
from diffiq.ingestion.excel import inspect_excel
from diffiq.services.dataset_selection import (
    DatasetSelection,
    SelectionError,
    Side,
    SourceFormat,
    UploadLimits,
    Worksheet,
)


def new_service(
    limits: UploadLimits | None = None,
    delimited: Callable[[bytes], tuple[Worksheet, ...]] = inspect_delimited,
) -> tuple[DatasetSelection, SessionResources]:
    resources = SessionResources("test-session")
    return DatasetSelection(
        "test-session",
        resources,
        {SourceFormat.EXCEL: inspect_excel, SourceFormat.DELIMITED: delimited},
        limits or UploadLimits(),
    ), resources


@pytest.mark.parametrize(("source_format", "target_format"), list(product(SourceFormat, repeat=2)))
def test_same_and_cross_format_selection(source_format, target_format, workbook_bytes):
    service, _ = new_service()
    for side, source_kind in zip(Side, (source_format, target_format), strict=True):
        if source_kind is SourceFormat.EXCEL:
            service.submit(side, source_kind, "book.xlsx", workbook_bytes())
            assert service.get(side).worksheet == "Visible Sheet"
        else:
            service.submit(side, source_kind, "data.tsv", b"a\tb\n1\t2")
            assert service.get(side).delimiter is None
        assert service.get(side).ready
        assert service.ready is (side is Side.TARGET)


@pytest.mark.parametrize("multi_side", list(Side))
def test_multi_sheet_selection_replacement_and_removal(multi_side, workbook_bytes):
    service, resources = new_service()
    other = Side.TARGET if multi_side is Side.SOURCE else Side.SOURCE
    workbook = workbook_bytes(layout="mixed")
    service.submit(other, SourceFormat.EXCEL, "sole.xlsx", workbook_bytes(layout="sole_hidden"))
    other_before = service.get(other)
    assert other_before.ready and other_before.worksheet == "Visible Sheet"
    service.submit(multi_side, SourceFormat.EXCEL, "mixed.xlsx", workbook)
    initial = service.get(multi_side)
    assert initial.upload is not None and initial.worksheet is None and not service.ready
    assert resources.read("test-session", initial.upload.handle) is workbook
    assert initial.upload.sha256 == hashlib.sha256(workbook).hexdigest()

    with pytest.raises(SelectionError, match="current workbook"):
        service.choose_worksheet(multi_side, initial.revision, "Chart")
    service.choose_worksheet(multi_side, initial.revision, "Archive")
    assert service.ready and service.get(other) is other_before
    service.choose_worksheet(multi_side, initial.revision, "Référence")
    assert service.get(multi_side).worksheet == "Référence"

    service.submit(multi_side, SourceFormat.EXCEL, "replacement.xlsx", workbook)
    assert service.get(multi_side).revision > initial.revision
    assert service.get(multi_side).worksheet is None
    with pytest.raises(SelectionError, match="current workbook"):
        service.choose_worksheet(multi_side, initial.revision, "Archive")
    with pytest.raises(KeyError):
        resources.read("test-session", initial.upload.handle)
    assert service.get(other) is other_before
    service.remove(multi_side)
    assert service.get(multi_side).upload is None and not service.ready
    assert other_before.upload is not None
    assert resources.size_bytes == other_before.upload.size_bytes


def test_delimiter_drafts_are_independent_and_recover_from_invalid_custom_draft():
    service, _ = new_service()
    service.submit(Side.SOURCE, SourceFormat.DELIMITED, "source.csv", b"A,B")
    service.submit(Side.TARGET, SourceFormat.DELIMITED, "target.tsv", b"A\tB")
    source = service.get(Side.SOURCE)
    target = service.get(Side.TARGET)
    assert source.delimiter is target.delimiter is None
    service.set_delimiter(Side.SOURCE, source.revision, "§")
    service.set_delimiter(Side.TARGET, target.revision, "\t")
    assert service.ready and service.get(Side.SOURCE).delimiter == "§"
    service.set_delimiter(Side.SOURCE, source.revision, "")
    assert not service.ready and "one printable" in service.get(Side.SOURCE).error
    assert service.get(Side.TARGET).delimiter == "\t"
    service.set_delimiter(Side.SOURCE, source.revision, None)
    assert service.ready and service.get(Side.SOURCE).delimiter is None


@pytest.mark.parametrize("suffix", [".csv", ".TSV", ".Txt", ".psv", ".dat", ".TAB"])
def test_approved_delimited_extensions_leave_automatic_draft(suffix):
    service, _ = new_service()
    service.submit(Side.SOURCE, SourceFormat.DELIMITED, "input" + suffix, b"\xe9|B\n1|2")
    current = service.get(Side.SOURCE)
    assert current.ready and current.delimiter is None


@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-le", "utf-32"])
def test_selection_accepts_common_wide_text_without_resolving_encoding(encoding):
    service, _ = new_service()
    service.submit(Side.SOURCE, SourceFormat.DELIMITED, "source.txt", "MZ|B\n1|2".encode(encoding))
    assert service.get(Side.SOURCE).ready


@pytest.mark.parametrize(
    ("filename", "data", "message"),
    [
        ("input.exe", b"abc", "supported file"),
        ("input.csv", b"PK\x03\x04wrong format", "binary"),
        ("input.txt", b"AB\x00CDEF\x00G", "binary"),
        ("input.dat", b"", "zero bytes"),
        ("input.tab", None, "unavailable"),
    ],
)
def test_rejected_uploads_are_unusable_and_sanitized(filename, data, message, caplog):
    service, resources = new_service()
    service.submit(Side.SOURCE, SourceFormat.DELIMITED, "../PRIVATE/" + filename, data)
    current = service.get(Side.SOURCE)
    assert current.upload is None and message in current.error
    assert "PRIVATE" not in current.error and "PRIVATE" not in caplog.text
    assert resources.size_bytes == 0


def test_real_byte_admission_precedes_inspection_and_failed_replacement_releases_original():
    calls = []

    def inspect(data):
        calls.append(data)
        return ()

    service, resources = new_service(UploadLimits(per_file_bytes=4, combined_bytes=7), inspect)
    service.submit(Side.SOURCE, SourceFormat.DELIMITED, "../Private<file>.csv", b"1234")
    assert service.get(Side.SOURCE).upload.filename == "Private_file_.csv"
    service.submit(Side.TARGET, SourceFormat.DELIMITED, "target.txt", b"1234")
    assert "7 bytes" in service.get(Side.TARGET).error
    service.submit(Side.TARGET, SourceFormat.DELIMITED, "target.txt", b"123")
    assert service.ready and resources.size_bytes == 7
    service.submit(Side.SOURCE, SourceFormat.DELIMITED, "source.txt", b"12345")
    assert "4 bytes" in service.get(Side.SOURCE).error
    assert not service.ready and resources.size_bytes == 3
    assert calls == [b"1234", b"123"]


def test_upload_handles_are_owner_checked():
    service, resources = new_service()
    service.submit(Side.SOURCE, SourceFormat.DELIMITED, "source.txt", b"A")
    handle = service.get(Side.SOURCE).upload.handle
    with pytest.raises(PermissionError):
        resources.read("other-session", handle)
    with pytest.raises(PermissionError):
        resources.release("other-session", handle)
    with pytest.raises(KeyError):
        SessionResources("other-session").read("other-session", handle)
    assert resources.read("test-session", handle) == b"A"


def test_chart_only_workbook_is_unusable(workbook_bytes):
    service, resources = new_service()
    service.submit(
        Side.SOURCE, SourceFormat.EXCEL, "chart.xlsx", workbook_bytes(layout="chart_only")
    )
    assert "no selectable worksheet" in service.get(Side.SOURCE).error
    assert resources.size_bytes == 0
