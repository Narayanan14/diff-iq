"""Application contracts and transitions for the two dataset selection slots."""

from collections.abc import Callable, Iterator, Mapping
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field, replace
from enum import StrEnum
from hashlib import sha256
from pathlib import PurePosixPath
from threading import RLock
from typing import Protocol

from pydantic import BaseModel, ConfigDict, PositiveInt

from diffiq.domain.sources import Side as Side
from diffiq.domain.sources import SourceFormat as SourceFormat

MIB = 1024 * 1024
EXCEL_SUFFIXES = frozenset({".xlsx"})
DELIMITED_SUFFIXES = frozenset({".csv", ".tsv", ".txt", ".psv", ".dat", ".tab"})


class Visibility(StrEnum):
    VISIBLE = "visible"
    HIDDEN = "hidden"
    VERY_HIDDEN = "veryHidden"


@dataclass(frozen=True)
class Worksheet:
    name: str
    visibility: Visibility


class UploadLimits(BaseModel):
    model_config = ConfigDict(frozen=True)

    per_file_bytes: PositiveInt = 50 * MIB
    combined_bytes: PositiveInt = 100 * MIB


class SelectionError(ValueError):
    """A controlled input rejection with user-facing corrective guidance."""


class UploadResources(Protocol):
    @property
    def size_bytes(self) -> int: ...

    def acquire(self, owner: str, content: bytes) -> str: ...
    def release(self, owner: str, handle: str) -> None: ...


Inspector = Callable[[bytes], tuple[Worksheet, ...]]


@dataclass(frozen=True)
class UploadMetadata:
    handle: str
    filename: str
    source_format: SourceFormat
    size_bytes: int
    sha256: str
    original_filename: str = field(default="", repr=False)


@dataclass(frozen=True)
class Selection:
    revision: int = 0
    upload: UploadMetadata | None = None
    worksheets: tuple[Worksheet, ...] = ()
    worksheet: str | None = None
    delimiter: str | None = None
    error: str | None = None
    worksheet_revision: int = 0

    @property
    def ready(self) -> bool:
        return (
            self.upload is not None
            and self.error is None
            and (self.upload.source_format is SourceFormat.DELIMITED or self.worksheet is not None)
        )


def _display_filename(name: str, suffix: str) -> str:
    basename = name.replace("\\", "/").rsplit("/", 1)[-1]
    stem = basename[: -len(suffix)]
    safe_stem = "".join(c if c.isalnum() or c in " ._-" else "_" for c in stem)
    return (safe_stem.strip(" .")[:150] or "upload") + suffix


class DatasetSelection:
    def __init__(
        self,
        owner: str,
        resources: UploadResources,
        inspectors: Mapping[SourceFormat, Inspector],
        limits: UploadLimits,
    ) -> None:
        self._owner = owner
        self._resources = resources
        self._inspectors = inspectors
        self.limits = limits
        self._slots = {side: Selection() for side in Side}
        self._lock = RLock()
        self._edits_protected = False
        self._invalidators: list[Callable[[Side], None]] = []

    def locked(self) -> AbstractContextManager[object]:
        """Serialize selection changes with ingestion admission and publication."""
        return self._lock

    @contextmanager
    def protect_edits(self) -> Iterator[None]:
        with self._lock:
            self.ensure_editable()
            self._edits_protected = True
        try:
            yield
        finally:
            with self._lock:
                self._edits_protected = False

    @property
    def edits_protected(self) -> bool:
        with self._lock:
            return self._edits_protected

    def ensure_editable(self) -> None:
        with self._lock:
            if self._edits_protected:
                raise SelectionError("Wait for active reconciliation before changing this session.")

    def on_input_change(self, invalidate: Callable[[Side], None]) -> None:
        with self._lock:
            self._invalidators.append(invalidate)

    def _invalidate(self, side: Side) -> None:
        for invalidate in self._invalidators:
            invalidate(side)

    def get(self, side: Side) -> Selection:
        with self._lock:
            return self._slots[side]

    @property
    def ready(self) -> bool:
        with self._lock:
            return all(selection.ready for selection in self._slots.values())

    def remove(self, side: Side) -> None:
        with self._lock:
            self.ensure_editable()
            current = self.get(side)
            if current.upload is not None:
                self._resources.release(self._owner, current.upload.handle)
            self._slots[side] = Selection(revision=current.revision + 1)
            self._invalidate(side)

    def submit(
        self, side: Side, source_format: SourceFormat, filename: str, content: bytes | None
    ) -> None:
        with self._lock:
            # The incoming upload is already held by the caller. Drop the old slot before
            # inspecting so its original is no longer retained by the application.
            self.remove(side)
            current = self.get(side)
            try:
                if content is None:
                    raise SelectionError(
                        "This upload is unavailable. Remove it and upload the file again."
                    )
                suffix = self._validate_upload(source_format, filename, len(content))
                worksheets = self._inspectors[source_format](content)
                if source_format is SourceFormat.EXCEL and not worksheets:
                    raise SelectionError(
                        "This workbook has no selectable worksheet. Upload another workbook."
                    )
                digest = sha256(content).hexdigest()
            except SelectionError as error:
                self._slots[side] = replace(current, error=str(error))
                return

            handle = self._resources.acquire(self._owner, content)
            self._slots[side] = replace(
                current,
                upload=UploadMetadata(
                    handle,
                    _display_filename(filename, suffix),
                    source_format,
                    len(content),
                    digest,
                    filename.replace("\\", "/").rsplit("/", 1)[-1],
                ),
                worksheets=worksheets,
                worksheet=worksheets[0].name if len(worksheets) == 1 else None,
            )

    def _validate_upload(self, source_format: SourceFormat, filename: str, size: int) -> str:
        basename = filename.replace("\\", "/").rsplit("/", 1)[-1]
        suffix = PurePosixPath(basename).suffix
        allowed = EXCEL_SUFFIXES if source_format is SourceFormat.EXCEL else DELIMITED_SUFFIXES
        if suffix.lower() not in allowed:
            extensions = ", ".join(sorted(allowed))
            raise SelectionError(
                f"Choose the matching source type or upload a supported file ({extensions})."
            )
        if size == 0:
            raise SelectionError("The upload has zero bytes. Choose a file with content.")
        if size > self.limits.per_file_bytes:
            raise SelectionError(
                f"Upload a file no larger than {self.limits.per_file_bytes:,} bytes."
            )
        existing = self._resources.size_bytes
        if existing + size > self.limits.combined_bytes:
            raise SelectionError(
                f"Choose smaller files. Both uploads must total at most {self.limits.combined_bytes:,} bytes."
            )
        return suffix

    def choose_worksheet(self, side: Side, revision: int, name: str | None) -> None:
        with self._lock:
            self.ensure_editable()
            current = self.get(side)
            if (
                current.revision != revision
                or not current.worksheets
                or (name is None and len(current.worksheets) == 1)
                or (name is not None and name not in {sheet.name for sheet in current.worksheets})
            ):
                raise SelectionError("Choose a worksheet from the current workbook.")
            if current.worksheet != name:
                self._slots[side] = replace(
                    current, worksheet=name, worksheet_revision=current.worksheet_revision + 1
                )
                self._invalidate(side)

    def set_delimiter(self, side: Side, revision: int, delimiter: str | None) -> None:
        with self._lock:
            self.ensure_editable()
            current = self.get(side)
            if (
                current.revision != revision
                or current.upload is None
                or current.upload.source_format is not SourceFormat.DELIMITED
            ):
                raise SelectionError("Choose a delimiter for the current delimited file.")
            if delimiter is not None and (
                len(delimiter) != 1 or (not delimiter.isprintable() and delimiter != "\t")
            ):
                self._slots[side] = replace(
                    current, error="Enter one printable delimiter character or choose Tab."
                )
                return
            if current.delimiter != delimiter or current.error is not None:
                self._slots[side] = replace(current, delimiter=delimiter, error=None)
