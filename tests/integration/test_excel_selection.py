"""R01-AC-001, AC-004 and AC-007 at the Excel adapter boundary."""

from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from diffiq.ingestion.excel import ArchiveLimits, inspect_excel
from diffiq.services.dataset_selection import SelectionError, Visibility, Worksheet


def rebuild(workbook: bytes, modifies: dict[str, bytes]) -> bytes:
    with BytesIO(workbook) as original, BytesIO() as rebuilt:
        with ZipFile(original) as reader, ZipFile(rebuilt, "w", ZIP_DEFLATED) as writer:
            for name in reader.namelist():
                if name not in modifies:
                    writer.writestr(name, reader.read(name))
            for name, data in modifies.items():
                writer.writestr(name, data)
        return rebuilt.getvalue()


def test_eligible_sheets_preserve_identity_visibility_and_order(workbook_bytes):
    book = workbook_bytes(layout="mixed")
    assert inspect_excel(book) == (
        Worksheet("Visible Sheet", Visibility.VISIBLE),
        Worksheet("Archive", Visibility.HIDDEN),
        Worksheet("Référence", Visibility.VERY_HIDDEN),
    )
    assert inspect_excel(workbook_bytes(layout="chart_only")) == ()


@pytest.mark.parametrize(
    "limits",
    [
        ArchiveLimits(entries=2),
        ArchiveLimits(directory_bytes=40),
        ArchiveLimits(expanded_bytes=120),
        ArchiveLimits(entry_bytes=100),
        ArchiveLimits(metadata_bytes=30),
    ],
)
def test_archive_budgets(workbook_bytes, limits):
    with pytest.raises(SelectionError, match="archive safety limit"):
        inspect_excel(workbook_bytes(), limits=limits)


def test_workbook_payload_is_passive_and_large_members_are_streamed(workbook_bytes, monkeypatch):
    book = workbook_bytes()
    book = rebuild(
        book,
        {
            "xl/sharedStrings.xml": b" " * 300_000,
            "xl/externalLinks/externalLink1.xml": b"https://example.invalid",
        },
    )
    opened = []
    stream_open = ZipFile.open

    def observed_open(archive, *args, **kwargs):
        member = stream_open(archive, *args, **kwargs)
        opened.append(member)
        return member

    monkeypatch.setattr(ZipFile, "open", observed_open)
    assert inspect_excel(book) == (Worksheet("Visible Sheet", Visibility.VISIBLE),)
    assert opened and all(member.closed for member in opened)


@pytest.mark.parametrize(
    "data", [b"not a ZIP", b"\xd0\xcf\x11\xe0a password-protected OLE container"]
)
def test_unsupported_or_encrypted_container_is_rejected(data):
    with pytest.raises(SelectionError, match="unencrypted .xlsx"):
        inspect_excel(data)


def test_malformed_content_and_unsafe_metadata_are_rejected(workbook_bytes):
    book = workbook_bytes()
    for changes in (
        {"xl/vbaProject.bin": b"inert macro fixture"},
        {"../unsafe": b"inert path fixture"},
        {"xl/workbook.xml": b"<!DOCTYPE workbook><workbook/>"},
        {"xl/worksheets/sheet1.xml": b"<different/>"},
        {"[Content_Types].xml": b"wrong content type"},
    ):
        with pytest.raises(SelectionError, match="unencrypted .xlsx"):
            inspect_excel(rebuild(book, changes))


def test_bad_zip_integrity_is_rejected(workbook_bytes):
    book = workbook_bytes()
    with pytest.raises(SelectionError):
        inspect_excel(book[:-22])
    with BytesIO() as stream:
        with ZipFile(stream, "w") as archive:
            archive.writestr("sheet.xml", b"marker at member start")
        damaged = stream.getvalue().replace(b"marker at member start", b"Marker at member start")
    with pytest.raises(SelectionError):
        inspect_excel(damaged)


def test_actual_expansion_is_checked_even_if_index_understates_size(workbook_bytes, monkeypatch):
    book = rebuild(workbook_bytes(), {"extra.xml": b"x" * 20_000})
    infolist = ZipFile.infolist

    def understated_index(archive):
        entries = infolist(archive)
        for entry in entries:
            if entry.filename == "extra.xml":
                entry.file_size = 1
        return entries

    monkeypatch.setattr(ZipFile, "infolist", understated_index)
    with pytest.raises(SelectionError, match="archive safety limit"):
        inspect_excel(book, limits=ArchiveLimits(entry_bytes=10_000))
