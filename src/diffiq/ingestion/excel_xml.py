"""Bounded XML element extraction for passive workbook reads."""

from collections.abc import Iterator
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from diffiq.domain.dataset import Diagnostic
from diffiq.services.ingestion_contracts import ExcelIngestionLimits, IngestionError


def excel_limit(resource: str) -> IngestionError:
    return IngestionError(
        Diagnostic(
            "EXCEL_LIMIT", f"The workbook exceeds the {resource} limit. Use a smaller sheet."
        )
    )


class _Elements:
    def __init__(
        self, root: str, paths: tuple[tuple[str, ...], ...], limits: ExcelIngestionLimits
    ) -> None:
        self.root = root
        self.paths = paths
        self.limits = limits
        self.path: list[str] = []
        self.nodes = 0
        self.text_chars = 0
        self.selected_chars = 0
        self.selected_depth = 0
        self.builder: ET.TreeBuilder | None = None
        self.ready: list[ET.Element] = []

    def start(self, tag: str, attributes: dict[str, str]) -> None:
        if not self.path and tag != self.root:
            raise BadZipFile
        self.path.append(tag)
        self.nodes += 1
        self.text_chars = 0
        attribute_chars = sum(len(key) + len(value) for key, value in attributes.items())
        if self.nodes > self.limits.xml_nodes or len(self.path) > self.limits.xml_depth:
            raise excel_limit("XML structure")
        if attribute_chars > self.limits.field_characters:
            raise excel_limit("XML attribute")
        if self.builder is None and any(
            len(path) == len(self.path) - 1
            and all(want == "*" or want == got for want, got in zip(path, self.path[1:]))
            for path in self.paths
        ):
            self.builder = ET.TreeBuilder()
            self.selected_depth = len(self.path)
            self.selected_chars = 0
        if self.builder is not None:
            self._count_selected(attribute_chars)
            self.builder.start(tag, attributes)

    def _count_selected(self, amount: int) -> None:
        self.selected_chars += amount
        if self.selected_chars > 4 * self.limits.field_characters:
            raise excel_limit("XML element content")

    def data(self, text: str) -> None:
        self.text_chars += len(text)
        if self.text_chars > self.limits.field_characters:
            raise excel_limit("XML field")
        if self.builder is not None:
            self._count_selected(len(text))
            self.builder.data(text)

    def end(self, tag: str) -> None:
        if self.builder is not None:
            self.builder.end(tag)
            if self.selected_depth == len(self.path):
                self.ready.append(self.builder.close())
                self.builder = None
        self.path.pop()
        self.text_chars = 0

    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        raise BadZipFile("Workbook parts cannot contain a DTD.")

    def close(self) -> None:
        return None


def elements(
    archive: ZipFile,
    part: str,
    namespace: str,
    root: str,
    patterns: tuple[tuple[str, ...], ...],
    limits: ExcelIngestionLimits,
    *,
    worksheet: bool = False,
) -> Iterator[ET.Element]:
    """Yield only selected subtrees, with byte, depth, token and text limits."""

    prefix = f"{{{namespace}}}"
    paths = tuple(tuple((tag if tag == "*" else prefix + tag) for tag in path) for path in patterns)
    budget = limits.worksheet_bytes if worksheet else limits.support_part_bytes
    member = archive.getinfo(part)
    if member.file_size > budget:
        raise excel_limit("expanded workbook part")
    target = _Elements(prefix + root, paths, limits)
    parser = ET.XMLParser(target=target)
    with archive.open(member) as stream:
        remaining = budget
        while data := stream.read(min(32_768, remaining + 1)):
            remaining -= len(data)
            if remaining < 0:
                raise excel_limit("expanded workbook part")
            parser.feed(data)
            yield from target.ready
            target.ready.clear()
        parser.close()
