"""Passive, bounded worksheet inspection of an OOXML package."""

import posixpath
import struct
import zlib
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

from openpyxl.packaging.workbook import ChildSheet  # type: ignore[import-untyped]
from pydantic import BaseModel, ConfigDict, PositiveInt

from diffiq.services.dataset_selection import MIB, SelectionError, Visibility, Worksheet

_PACKAGE_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
_CONTENT_TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
_OOXML = "http://schemas.openxmlformats.org"
_STRICT = "http://purl.oclc.org/ooxml"
_DOCUMENT_REL = f"{_OOXML}/officeDocument/2006/relationships"
_STRICT_REL = f"{_STRICT}/officeDocument/relationships"
_WORKBOOK_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"
_WORKSHEET_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"
_CHUNK = 64 * 1024
_EOCD = struct.Struct("<4s4H2IH")
_LOCAL = struct.Struct("<4s5H3I2H")
_INVALID = "This workbook is invalid or unsupported. Upload an unencrypted .xlsx workbook."
_LIMIT = "This workbook exceeds an archive safety limit. Upload a smaller workbook."


class ArchiveLimits(BaseModel):
    model_config = ConfigDict(frozen=True)

    entries: PositiveInt = 2048
    directory_bytes: PositiveInt = MIB
    expanded_bytes: PositiveInt = 128 * MIB
    entry_bytes: PositiveInt = 64 * MIB
    metadata_bytes: PositiveInt = 2 * MIB


class _NoDoctype(ET.TreeBuilder):
    def __init__(self) -> None:
        super().__init__()
        self._depth = 0
        self._nodes = 0

    def start(self, tag: str, attrs: dict[str, str]) -> ET.Element:
        self._depth += 1
        self._nodes += 1
        if self._depth > 64 or self._nodes > 100_000:
            raise SelectionError(_LIMIT)
        return super().start(tag, attrs)

    def end(self, tag: str) -> ET.Element:
        self._depth -= 1
        return super().end(tag)

    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        raise BadZipFile("Workbook metadata cannot contain a DTD.")


class _RootFound(Exception):
    pass


class _RootOnly(_NoDoctype):
    def start(self, tag: str, attrs: dict[str, str]) -> ET.Element:
        raise _RootFound(tag)


def inspect_excel(content: bytes, *, limits: ArchiveLimits | None = None) -> tuple[Worksheet, ...]:
    budget = limits or ArchiveLimits()
    try:
        with open_excel(content, budget) as (_, workbook):
            return tuple(part.worksheet for part in workbook.sheets)
    except SelectionError:
        raise
    except (
        BadZipFile,
        ET.ParseError,
        KeyError,
        TypeError,
        ValueError,
        RuntimeError,
        OSError,
        EOFError,
        zlib.error,
    ):
        raise SelectionError(_INVALID) from None


@dataclass(frozen=True, slots=True)
class WorksheetPart:
    worksheet: Worksheet
    path: str


@dataclass(frozen=True, slots=True)
class WorkbookParts:
    namespace: str
    relationships_namespace: str
    path: str
    workbook: ET.Element
    relationships: dict[str, ET.Element]
    sheets: tuple[WorksheetPart, ...]

    def supporting_part(self, role: str) -> str | None:
        matches = [
            relationship
            for relationship in self.relationships.values()
            if relationship.get("Type") == f"{self.relationships_namespace}/{role}"
        ]
        if len(matches) > 1:
            raise BadZipFile
        return _part_target(self.path, matches[0]) if matches else None


@contextmanager
def open_excel(content: bytes, limits: ArchiveLimits) -> Iterator[tuple[ZipFile, WorkbookParts]]:
    count = _central_directory_count(content, limits)
    with BytesIO(content) as stream, ZipFile(stream) as archive:
        _validate_archive(content, archive, count, limits)
        yield archive, _workbook_parts(archive, limits)


def _central_directory_count(content: bytes, limits: ArchiveLimits) -> int:
    # Bound central directory allocation before ZipFile builds its member index.
    offset = content.rfind(b"PK\x05\x06", max(0, len(content) - 65557))
    if offset < 0 or offset + _EOCD.size > len(content):
        raise BadZipFile
    _, disk, directory_disk, disk_count, count, size, start, comment = _EOCD.unpack_from(
        content, offset
    )
    if (
        disk
        or directory_disk
        or disk_count != count
        or start + size != offset
        or offset + _EOCD.size + comment != len(content)
        or not content.startswith(b"PK\x03\x04")
    ):
        raise BadZipFile
    if count > limits.entries or size > limits.directory_bytes:
        raise SelectionError(_LIMIT)
    return int(count)


def _validate_archive(content: bytes, archive: ZipFile, count: int, limits: ArchiveLimits) -> None:
    entries = archive.infolist()
    names: set[str] = set()
    if len(entries) != count:
        raise BadZipFile
    if sum(member.file_size for member in entries) > limits.expanded_bytes:
        raise SelectionError(_LIMIT)

    total = 0
    for member in entries:
        name = member.orig_filename
        if (
            not name
            or name != member.filename
            or name in names
            or "\\" in name
            or ":" in name
            or any(part in ("", ".", "..") for part in name.rstrip("/").split("/"))
            or member.flag_bits & (1 | 32 | 64 | 8192)
            or member.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
        ):
            raise BadZipFile
        if posixpath.basename(name).lower().startswith("vbaproject"):
            raise BadZipFile
        names.add(name)
        available = min(limits.entry_bytes, limits.expanded_bytes - total)
        if member.file_size > available:
            raise SelectionError(_LIMIT)
        # ZipFile checks the local entry name and overlapping entries. Measure and
        # check the complete decoded stream independently of its declared size.
        with archive.open(member):
            total += _verify_member(content, member, available)


def _verify_member(content: bytes, member: ZipInfo, available: int) -> int:
    offset = member.header_offset
    if offset < 0 or offset + _LOCAL.size > len(content):
        raise BadZipFile
    signature, _, flags, method, *_, name_size, extra_size = _LOCAL.unpack_from(content, offset)
    if signature != b"PK\x03\x04" or flags != member.flag_bits or method != member.compress_type:
        raise BadZipFile
    start = offset + _LOCAL.size + name_size + extra_size
    end = start + member.compress_size
    if end > len(content):
        raise BadZipFile

    size = checksum = 0
    decoder = zlib.decompressobj(-zlib.MAX_WBITS) if method == ZIP_DEFLATED else None
    for position in range(start, end, _CHUNK):
        chunk = content[position : min(position + _CHUNK, end)]
        while chunk:
            if decoder is None:
                expanded, chunk = chunk, b""
            else:
                expanded = decoder.decompress(chunk, min(_CHUNK, available - size + 1))
                chunk = decoder.unconsumed_tail
                if decoder.unused_data:
                    raise BadZipFile
            size += len(expanded)
            if size > available:
                raise SelectionError(_LIMIT)
            checksum = zlib.crc32(expanded, checksum)

    if (
        (decoder is not None and not decoder.eof)
        or size != member.file_size
        or checksum != member.CRC
    ):
        raise BadZipFile
    return size


def _read_xml(archive: ZipFile, name: str, limits: ArchiveLimits, tag: str) -> ET.Element:
    member = archive.getinfo(name)
    if member.file_size > limits.metadata_bytes:
        raise SelectionError(_LIMIT)
    with archive.open(member) as stream:
        data = stream.read(limits.metadata_bytes + 1)
    if len(data) > limits.metadata_bytes:
        raise SelectionError(_LIMIT)
    element = ET.fromstring(data, parser=ET.XMLParser(target=_NoDoctype()))
    if element.tag != tag:
        raise BadZipFile
    return element


def _part_target(source: str, relationship: ET.Element) -> str:
    if relationship.get("TargetMode", "Internal") != "Internal":
        raise BadZipFile
    target = urlsplit(relationship.attrib["Target"])
    path = unquote(target.path)
    if (
        target.scheme
        or target.netloc
        or target.query
        or target.fragment
        or not path
        or "\\" in path
    ):
        raise BadZipFile
    if path.startswith("/"):
        path = path[1:]
    else:
        path = posixpath.join(posixpath.dirname(source), path)
    normalized = posixpath.normpath(path)
    if normalized == ".." or normalized.startswith("../"):
        raise BadZipFile
    return normalized


def _check_worksheet_root(archive: ZipFile, path: str, namespace: str, limit: int) -> None:
    parser = ET.XMLParser(target=_RootOnly())
    remaining = limit
    with archive.open(path) as stream:
        try:
            while remaining:
                data = stream.read(min(4096, remaining))
                if not data:
                    break
                parser.feed(data)
                remaining -= len(data)
        except _RootFound as root:
            if root.args == (f"{{{namespace}}}worksheet",):
                return
            raise BadZipFile from None
    if not remaining:
        raise SelectionError(_LIMIT)
    raise BadZipFile


def _workbook_parts(archive: ZipFile, limits: ArchiveLimits) -> WorkbookParts:
    manifest = _read_xml(archive, "[Content_Types].xml", limits, f"{{{_CONTENT_TYPES}}}Types")
    content_types = {
        item.attrib["PartName"].removeprefix("/"): item.attrib["ContentType"]
        for item in manifest.findall(f"{{{_CONTENT_TYPES}}}Override")
    }
    if any(
        "macroenabled" in item.get("ContentType", "").lower()
        or "vbaproject" in item.get("ContentType", "").lower()
        for item in manifest
    ):
        raise BadZipFile
    office = _read_xml(archive, "_rels/.rels", limits, f"{{{_PACKAGE_REL}}}Relationships")
    workbook_links = [
        item
        for item in office
        if item.get("Type") in {f"{rel}/officeDocument" for rel in (_DOCUMENT_REL, _STRICT_REL)}
    ]
    if len(workbook_links) != 1:
        raise BadZipFile
    workbook_path = _part_target("", workbook_links[0])
    if content_types.get(workbook_path) != _WORKBOOK_TYPE:
        raise BadZipFile

    strict = workbook_links[0].get("Type") == f"{_STRICT_REL}/officeDocument"
    rel_ns = _STRICT_REL if strict else _DOCUMENT_REL
    main_ns = f"{_STRICT}/spreadsheetml/main" if strict else f"{_OOXML}/spreadsheetml/2006/main"
    workbook = _read_xml(archive, workbook_path, limits, f"{{{main_ns}}}workbook")
    sheets = workbook.find(f"{{{main_ns}}}sheets")
    if sheets is None or not len(sheets):
        return WorkbookParts(main_ns, rel_ns, workbook_path, workbook, {}, ())
    part = PurePosixPath(workbook_path)
    relations = _read_xml(
        archive,
        str(part.parent / "_rels" / (part.name + ".rels")),
        limits,
        f"{{{_PACKAGE_REL}}}Relationships",
    )
    by_id = {item.attrib["Id"]: item for item in relations}
    if len(by_id) != len(relations):
        raise BadZipFile

    names: set[str] = set()
    paths: set[str] = set()
    worksheets = []
    for element in sheets.findall(f"{{{main_ns}}}sheet"):
        properties = ET.Element(element.tag, element.attrib)
        identifier = properties.attrib.pop(f"{{{rel_ns}}}id")
        # Decode only sheet name, ID and visibility with openpyxl. Related objects
        # and worksheet XML are never parsed by the metadata inspector.
        sheet = ChildSheet.from_tree(properties)
        relationship = by_id[identifier]
        if relationship.get("Type") != f"{rel_ns}/worksheet":
            continue
        path = _part_target(workbook_path, relationship)
        if (
            content_types.get(path) != _WORKSHEET_TYPE
            or archive.getinfo(path).file_size == 0
            or not sheet.name
            or sheet.name.casefold() in names
            or path in paths
        ):
            raise BadZipFile
        _check_worksheet_root(archive, path, main_ns, limits.metadata_bytes)
        names.add(sheet.name.casefold())
        paths.add(path)
        worksheets.append(WorksheetPart(Worksheet(sheet.name, Visibility(sheet.state)), path))
    return WorkbookParts(main_ns, rel_ns, workbook_path, workbook, by_id, tuple(worksheets))
