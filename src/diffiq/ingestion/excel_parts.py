"""Decode only the supporting workbook metadata needed for an Excel dataset."""

import re
from dataclasses import dataclass
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from openpyxl.styles.numbers import BUILTIN_FORMATS  # type: ignore[import-untyped]

from diffiq.domain.excel_evidence import ExcelStyle
from diffiq.ingestion.excel import WorkbookParts
from diffiq.ingestion.excel_xml import elements, excel_limit
from diffiq.services.ingestion_contracts import ExcelIngestionLimits

_EXCEL_ESCAPE = re.compile(r"_x([0-9a-fA-F]{4})_")
_UNSIGNED = re.compile(r"[0-9]{1,10}")
_DYNAMIC_ARRAY = "{http://schemas.microsoft.com/office/spreadsheetml/2017/dynamicarray}"


@dataclass(frozen=True, slots=True)
class SupportingParts:
    epoch: str
    strings: tuple[str, ...]
    styles: tuple[ExcelStyle, ...]
    dynamic_metadata_indices: frozenset[int]


def uint(value: str) -> int:
    if not _UNSIGNED.fullmatch(value):
        raise BadZipFile
    return int(value)


def flag(value: str) -> bool:
    if value in ("1", "true"):
        return True
    if value in ("0", "false"):
        return False
    raise BadZipFile


def decode_text(value: str) -> str:
    if "_x" not in value:
        return value
    decoded = _EXCEL_ESCAPE.sub(lambda match: chr(int(match[1], 16)), value)
    # OOXML encodes UTF-16 code units. Preserve the represented scalar values.
    return decoded.encode("utf-16-le", "surrogatepass").decode("utf-16-le")


def rich_text(element: ET.Element, prefix: str, *, decode: bool = True) -> str:
    parts = []
    for child in element:
        if child.tag == prefix + "t":
            parts.append(child.text or "")
        elif child.tag == prefix + "r":
            text = child.find(prefix + "t")
            if text is None:
                raise BadZipFile
            parts.append(text.text or "")
        elif child.tag not in (prefix + "rPh", prefix + "phoneticPr", prefix + "extLst"):
            raise BadZipFile
    return "".join(map(decode_text, parts) if decode else parts)


def _shared_strings(
    archive: ZipFile, parts: WorkbookParts, limits: ExcelIngestionLimits
) -> tuple[str, ...]:
    path = parts.supporting_part("sharedStrings")
    if path is None:
        return ()
    prefix = f"{{{parts.namespace}}}"
    strings: list[str] = []
    chars = 0
    for element in elements(archive, path, parts.namespace, "sst", (("si",),), limits):
        text = rich_text(element, prefix)
        chars += len(text)
        if (
            len(strings) >= limits.shared_strings
            or chars > limits.shared_string_characters
            or len(text) > limits.field_characters
        ):
            raise excel_limit("shared string")
        strings.append(text)
    return tuple(strings)


def _styles(
    archive: ZipFile, parts: WorkbookParts, limits: ExcelIngestionLimits
) -> tuple[ExcelStyle, ...]:
    path = parts.supporting_part("styles")
    if path is None:
        return (ExcelStyle(0, "General"),)
    # Base and cell XF entries share a tag, so extract the two paths separately.
    prefix = f"{{{parts.namespace}}}"
    aux = (("numFmts", "numFmt"), ("cellStyleXfs", "xf"))
    custom: dict[int, str] = {}
    base: list[int] = []
    for element in elements(archive, path, parts.namespace, "styleSheet", aux, limits):
        if len(base) + len(custom) >= limits.styles:
            raise excel_limit("style")
        number_id = uint(element.get("numFmtId", "0"))
        if element.tag == prefix + "numFmt":
            if number_id in custom:
                raise BadZipFile
            custom[number_id] = element.attrib["formatCode"]
        else:
            base.append(number_id)
    styles: list[ExcelStyle] = []
    for element in elements(
        archive, path, parts.namespace, "styleSheet", (("cellXfs", "xf"),), limits
    ):
        if len(styles) >= limits.styles:
            raise excel_limit("style")
        number_id = uint(element.get("numFmtId", "0"))
        inherited = element.get("xfId")
        if inherited is not None and (
            "numFmtId" not in element.attrib or not flag(element.get("applyNumberFormat", "1"))
        ):
            number_id = base[uint(inherited)]
        format_code = custom.get(number_id, BUILTIN_FORMATS.get(number_id))
        if format_code is None and number_id >= 164:
            raise BadZipFile
        styles.append(ExcelStyle(number_id, format_code))
    return tuple(styles) or (ExcelStyle(0, "General"),)


def _dynamic_indices(
    archive: ZipFile, parts: WorkbookParts, limits: ExcelIngestionLimits
) -> frozenset[int]:
    path = parts.supporting_part("sheetMetadata")
    if path is None:
        return frozenset()
    prefix = f"{{{parts.namespace}}}"
    paths = (("metadataTypes", "metadataType"), ("futureMetadata",), ("cellMetadata", "bk"))
    types: list[str] = []
    dynamic: set[int] = set()
    cells: list[tuple[int, int] | None] = []
    for item in elements(archive, path, parts.namespace, "metadata", paths, limits):
        if len(types) + len(dynamic) + len(cells) >= limits.styles:
            raise excel_limit("cell metadata")
        if item.tag == prefix + "metadataType":
            types.append(item.get("name", ""))
        elif item.tag == prefix + "futureMetadata" and item.get("name") == "XLDAPR":
            for offset, record in enumerate(item.findall(prefix + "bk")):
                entry = record.find(f".//{_DYNAMIC_ARRAY}dynamicArrayProperties")
                if entry is not None and flag(entry.get("fDynamic", "0")):
                    dynamic.add(offset)
                    if len(dynamic) > limits.styles:
                        raise excel_limit("cell metadata")
        elif item.tag == prefix + "bk":
            records = item.findall(prefix + "rc")
            cells.append(
                (uint(records[0].attrib["t"]), uint(records[0].attrib["v"]))
                if len(records) == 1
                else None
            )
    return frozenset(
        index
        for index, record in enumerate(cells, 1)
        if record is not None
        and 1 <= record[0] <= len(types)
        and types[record[0] - 1] == "XLDAPR"
        and record[1] in dynamic
    )


def supporting_parts(
    archive: ZipFile, parts: WorkbookParts, limits: ExcelIngestionLimits
) -> SupportingParts:
    props = parts.workbook.find(f"{{{parts.namespace}}}workbookPr")
    epoch = "1904" if props is not None and flag(props.get("date1904", "0")) else "1900"
    return SupportingParts(
        epoch,
        _shared_strings(archive, parts, limits),
        _styles(archive, parts, limits),
        _dynamic_indices(archive, parts, limits),
    )
