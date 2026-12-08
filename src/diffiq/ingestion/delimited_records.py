"""Single strict record grammar for delimiter sampling and full delimited parsing."""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import Enum, auto
from io import StringIO

from diffiq.domain.dataset import Diagnostic, RecordLocation
from diffiq.services.ingestion_contracts import DelimitedSettings, IngestionError, IngestionLimits


@dataclass(frozen=True, slots=True)
class Record:
    location: RecordLocation
    fields: tuple[str | None, ...]
    physically_blank: bool
    characters: int


class _FieldState(Enum):
    START = auto()
    PLAIN = auto()
    QUOTED = auto()
    CLOSED = auto()


def _units(chunks: Iterable[str], *, final: bool) -> Iterator[str]:
    """Join CRLF across chunk boundaries while retaining exact field contents."""
    pending_cr = False
    for chunk in chunks:
        for char in chunk:
            if pending_cr:
                pending_cr = False
                if char == "\n":
                    yield "\r\n"
                    continue
                yield "\r"
            if char == "\r":
                pending_cr = True
            else:
                yield char
    if pending_cr and final:
        yield "\r"


class _Tokenizer:
    def __init__(
        self, settings: DelimitedSettings, delimiter: str | None, limits: IngestionLimits
    ) -> None:
        self.settings = settings
        self.delimiter = delimiter
        self.limits = limits
        self.line = self.first_line = self.ordinal = 1
        self.state = _FieldState.START
        self.field = StringIO()
        self.fields: list[str | None] = []
        self.field_size = self.record_size = self.scanned_cells = 0
        self.escaped = False

    def error(self, code: str, message: str, *, reliable_end: bool = False) -> IngestionError:
        location = RecordLocation(
            record=self.ordinal,
            line_start=self.first_line,
            line_end=self.line if reliable_end else None,
        )
        return IngestionError(Diagnostic(code, message, location))

    def consume(self, token: str) -> Record | None:
        newline = token in ("\r", "\n", "\r\n")
        if token == "\x00":
            raise self.error(
                "DECODED_NUL",
                f"Remove the NUL character on physical line {self.line:,} or replace the file.",
            )
        if newline and self.state is not _FieldState.QUOTED and not self.escaped:
            record = self.finish()
            self.line += 1
            self.first_line = self.line
            return record

        self.record_size += len(token)
        if self.record_size > self.limits.record_characters:
            raise self.error("RECORD_LIMIT", "A record exceeds the parsing limit. Shorten it.")
        if self.escaped:
            self._consume_escape(token, newline)
        elif self.state is _FieldState.CLOSED:
            if token == self.settings.quote and self.settings.double_quote:
                self._append(token)
                self.state = _FieldState.QUOTED
            elif token == self.delimiter:
                self._finish_field()
            else:
                raise self.error("INVALID_QUOTE", "Remove unexpected text after a closing quote.")
        elif token == self.settings.escape:
            if self.state is _FieldState.START:
                self.state = _FieldState.PLAIN
            self.escaped = True
        elif self.state is _FieldState.QUOTED:
            if token == self.settings.quote:
                self.state = _FieldState.CLOSED
            else:
                self._append(token)
        elif token == self.delimiter:
            self._finish_field()
        elif token == self.settings.quote:
            if self.state is not _FieldState.START:
                raise self.error(
                    "INVALID_QUOTE", "Quote the whole field or escape the literal quote."
                )
            self.state = _FieldState.QUOTED
        else:
            self._append(token)
            self.state = _FieldState.PLAIN

        if newline:
            self.line += 1
        return None

    def _consume_escape(self, token: str, newline: bool) -> None:
        if not newline and token not in (self.settings.escape, self.settings.quote, self.delimiter):
            raise self.error("INVALID_ESCAPE", "Correct the escape sequence in this record.")
        self.escaped = False
        self._append(token)

    def _append(self, text: str) -> None:
        self.field_size += len(text)
        if self.field_size > self.limits.field_characters:
            raise self.error("FIELD_LIMIT", "A field exceeds the parsing limit. Shorten it.")
        self.field.write(text)

    def _finish_field(self) -> None:
        if len(self.fields) >= self.limits.columns:
            raise self.error("COLUMN_LIMIT", "A record exceeds the supported number of fields.")
        self.scanned_cells += 1
        if self.scanned_cells > self.limits.scan_cells:
            raise self.error("SCAN_CELL_LIMIT", "This input has too many fields to scan.")
        value = self.field.getvalue() if self.state is not _FieldState.START else None
        self.fields.append(value)
        self.field = StringIO()
        self.field_size = 0
        self.state = _FieldState.START

    def finish(self) -> Record:
        if self.ordinal > self.limits.scan_records:
            raise self.error(
                "SCAN_LIMIT", "This input has too many logical records. Use a smaller file."
            )
        blank = self.record_size == 0
        if not blank:
            self._finish_field()
        record = Record(
            RecordLocation(self.ordinal, self.first_line, self.line),
            tuple(self.fields),
            blank,
            self.record_size,
        )
        self.ordinal += 1
        self.fields = []
        self.record_size = 0
        return record

    def end_of_input(self) -> Record | None:
        if self.escaped:
            raise self.error("INVALID_ESCAPE", "Complete the trailing escape sequence.")
        if self.state is _FieldState.QUOTED:
            raise self.error("UNCLOSED_QUOTE", "Close the quoted field before the end of the file.")
        if self.record_size:
            return self.finish()
        return None


def records(
    chunks: Iterable[str],
    settings: DelimitedSettings,
    delimiter: str | None,
    limits: IngestionLimits,
    *,
    final: bool = True,
) -> Iterator[Record]:
    tokenizer = _Tokenizer(settings, delimiter, limits)
    for token in _units(chunks, final=final):
        record = tokenizer.consume(token)
        if record is not None:
            yield record
    if final:
        record = tokenizer.end_of_input()
        if record is not None:
            yield record
