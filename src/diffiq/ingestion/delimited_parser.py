"""Bounded delimited ingestion. One grammar governs detection and original values."""

from collections import Counter, deque
from collections.abc import Iterator
from dataclasses import replace
from itertools import islice

import polars as pl

from diffiq.domain.dataset import (
    ColumnDescriptor,
    Dataset,
    DatasetIdentity,
    Diagnostic,
    RecordLocation,
    ValueKind,
)
from diffiq.ingestion.delimited import has_binary_signature
from diffiq.ingestion.delimited_records import Record, records
from diffiq.ingestion.text_encoding import Decoding, decoded_chunks, resolve_decoding
from diffiq.services.ingestion_contracts import (
    COMMON_DELIMITERS,
    DelimitedSettings,
    DelimiterMethod,
    EffectiveDelimitedSettings,
    Encoding,
    IngestionError,
    IngestionLimits,
)

_LINEAGE_SCHEMA = {
    "record_id": pl.UInt64,
    "original_record": pl.UInt64,
    "line_start": pl.UInt64,
    "line_end": pl.UInt64,
    "ingested_row": pl.UInt64,
    "physically_blank": pl.Boolean,
}


def parse_delimited(
    content: bytes,
    identity: DatasetIdentity,
    settings: DelimitedSettings,
    *,
    limits: IngestionLimits | None = None,
) -> Dataset[EffectiveDelimitedSettings]:
    limits = limits or IngestionLimits()
    _validate_settings(settings, limits)
    if len(content) != identity.size_bytes:
        raise IngestionError(Diagnostic("UPLOAD_UNAVAILABLE", "Select the original file again."))
    if has_binary_signature(content):
        raise IngestionError(
            Diagnostic("BINARY_FORMAT", "Replace the binary file with delimited text.")
        )
    decoding = resolve_decoding(content, settings.encoding)
    detected, reliable = _detect(content, decoding, settings, limits)
    if settings.delimiter_method is DelimiterMethod.AUTOMATIC and not reliable:
        raise IngestionError(
            Diagnostic(
                "DELIMITER_REVIEW",
                "The delimiter cannot be determined reliably. Choose a delimiter or single-column mode.",
            )
        )
    delimiter = (
        settings.delimiter if settings.delimiter_method is DelimiterMethod.MANUAL else detected
    )
    effective = EffectiveDelimitedSettings(
        settings, decoding.encoding, decoding.bom, delimiter, detected, reliable
    )
    source = records(
        decoded_chunks(content, decoding, limits.decode_chunk_bytes), settings, delimiter, limits
    )
    headers, body = _positional_scope(source, settings, limits)
    warnings: list[Diagnostic] = []
    if decoding.bom is not None and settings.encoding is None:
        warnings.append(
            Diagnostic(
                "BOM_ENCODING", f"Selected {decoding.encoding.value} from the byte-order mark."
            )
        )
    return _build_dataset(identity, effective, headers, body, warnings, limits)


def _validate_settings(settings: DelimitedSettings, limits: IngestionLimits) -> None:
    if settings.encoding is not None and not isinstance(settings.encoding, Encoding):
        raise IngestionError(
            Diagnostic("UNSUPPORTED_ENCODING", "Choose a supported text encoding.")
        )
    if not isinstance(settings.delimiter_method, DelimiterMethod):
        raise IngestionError(
            Diagnostic("INVALID_DIALECT", "Choose automatic or manual delimiter selection.")
        )
    header = settings.header_row
    if (header is not None and not 1 <= header <= limits.scan_records) or not (
        0 <= settings.footer_rows <= limits.scan_records
    ):
        raise IngestionError(
            Diagnostic(
                "INVALID_ROW_SCOPE",
                "Choose a valid one-based header record and a nonnegative footer count within the parsing limits.",
            )
        )
    glyphs = [
        value
        for value in (settings.quote, settings.escape, settings.delimiter)
        if value is not None
    ]
    if (
        any(len(value) != 1 or (not value.isprintable() and value != "\t") for value in glyphs)
        or len(set(glyphs)) != len(glyphs)
        or (
            settings.delimiter is not None
            and settings.delimiter_method is DelimiterMethod.AUTOMATIC
        )
    ):
        raise IngestionError(
            Diagnostic(
                "INVALID_DIALECT",
                "Use distinct printable single-character delimiter, quote and escape settings.",
            )
        )


def _sample(content: bytes, decoding: Decoding, limits: IngestionLimits) -> tuple[str, bool]:
    remaining = limits.detection_characters
    parts: list[str] = []
    for chunk in decoded_chunks(content, decoding, limits.decode_chunk_bytes):
        if len(chunk) > remaining:
            parts.append(chunk[:remaining])
            return "".join(parts), False
        parts.append(chunk)
        remaining -= len(chunk)
    return "".join(parts), True


def _detect(
    content: bytes, decoding: Decoding, settings: DelimitedSettings, limits: IngestionLimits
) -> tuple[str | None, bool]:
    sample, final = _sample(content, decoding, limits)
    if final and not sample.strip("\r\n"):
        raise IngestionError(
            Diagnostic("NO_STRUCTURE", "The file contains no usable data or headers.")
        )
    possibilities = [
        delimiter
        for delimiter in COMMON_DELIMITERS
        if delimiter not in (settings.quote, settings.escape)
    ]
    evidence = {
        delimiter: _sample_widths(sample, final, settings, delimiter, limits)
        for delimiter in possibilities
    }
    multicols = [
        delimiter
        for delimiter, widths in evidence.items()
        if widths and len(widths) >= 2 and len(set(widths)) == 1 and widths[0] > 1
    ]
    if len(multicols) == 1:
        return multicols[0], True
    # Single-column interpretation is reliable only if alternatives cannot
    # plausibly delimit these records. Missing or incomplete evidence stays pending.
    single = evidence and all(
        len(widths) >= 2 and set(widths) == {1} for widths in evidence.values()
    )
    if not single and settings.delimiter_method is DelimiterMethod.AUTOMATIC and "\x00" in sample:
        prefix = sample[: sample.index("\x00")]
        line = 1 + prefix.count("\n") + prefix.count("\r") - prefix.count("\r\n")
        raise IngestionError(
            Diagnostic(
                "DECODED_NUL",
                f"Remove the NUL character on physical line {line:,} or replace the file.",
            )
        )
    return None, bool(single)


def _sample_widths(
    sample: str,
    final: bool,
    settings: DelimitedSettings,
    delimiter: str,
    limits: IngestionLimits,
) -> list[int]:
    selected: list[Record] = []
    try:
        for record in islice(
            records((sample,), settings, delimiter, limits, final=final),
            limits.detection_records,
        ):
            selected.append(record)
    except IngestionError:
        # Only records complete before a malformed candidate boundary are evidence.
        # The full parser reports failure using the selected dialect.
        pass
    header_offset = (settings.header_row or 1) - 1
    # Keep the actual header for width evidence and skip only complete, known footer records.
    selected = selected[header_offset:]
    if settings.footer_rows:
        # A sample tail may overlap the actual footer. Keep it out of the evidence.
        selected = selected[: -settings.footer_rows]
    return [len(record.fields) for record in selected if not record.physically_blank]


def _positional_scope(
    source: Iterator[Record], settings: DelimitedSettings, limits: IngestionLimits
) -> tuple[tuple[str | None, ...], Iterator[Record]]:
    if settings.header_row is None:
        return (), _without_footer(source, settings.footer_rows, limits)
    header = next(islice(source, settings.header_row - 1, settings.header_row), None)
    if header is None:
        raise IngestionError(
            Diagnostic(
                "HEADER_NOT_FOUND",
                "The configured header record does not exist. Correct the header position.",
            )
        )
    return header.fields, _without_footer(source, settings.footer_rows, limits)


def _without_footer(
    source: Iterator[Record], count: int, limits: IngestionLimits
) -> Iterator[Record]:
    if count == 0:
        yield from source
        return
    trailing: deque[Record] = deque()
    chars = cells = 0
    for record in source:
        if len(trailing) == count:
            body_record = trailing.popleft()
            chars -= body_record.characters
            cells -= max(1, len(body_record.fields))
            yield body_record
        chars += record.characters
        cells += max(1, len(record.fields))
        if chars > limits.footer_characters or cells > limits.footer_cells:
            raise IngestionError(
                Diagnostic(
                    "FOOTER_LIMIT",
                    "The footer window exceeds the parsing budget. Reduce the footer size.",
                )
            )
        trailing.append(record)
    if len(trailing) < count:
        raise IngestionError(
            Diagnostic(
                "FOOTER_NOT_FOUND",
                "The footer count exceeds the available records after the header.",
            )
        )


def _field_count_error(record: Record, width: int) -> IngestionError:
    return IngestionError(
        Diagnostic(
            "RECORD_WIDTH",
            "Correct the field count or choose the matching parsing settings.",
            record.location,
            width,
            len(record.fields),
        )
    )


class _ColumnarBuilder:
    def __init__(self, width: int, limits: IngestionLimits) -> None:
        self.width = width
        self.limits = limits
        self.ids = [f"column_{i}" for i in range(1, width + 1)]
        self.value_schema = dict.fromkeys(self.ids, pl.String)
        self.populated = [False] * width
        self.rows = 0
        self.batch_characters = 0
        self.values: list[tuple[str | None, ...]] = []
        self.locators: list[tuple[int, int, int, int, int, bool]] = []
        self.value_batches: list[pl.DataFrame] = []
        self.lineage_batches: list[pl.DataFrame] = []

    def append(self, record: Record) -> None:
        if self.rows >= self.limits.rows or (self.rows + 1) * self.width > self.limits.cells:
            raise IngestionError(
                Diagnostic(
                    "DATASET_LIMIT",
                    "The dataset exceeds the row or cell budget. Use a smaller input.",
                    record.location,
                )
            )
        if self.values and (
            len(self.values) >= self.limits.batch_rows
            or self.batch_characters + record.characters > self.limits.batch_characters
        ):
            self._flush()
        self.rows += 1
        fields = (None,) * self.width if record.physically_blank else record.fields
        for i, field in enumerate(fields):
            if field is not None:
                self.populated[i] = True
        self.values.append(fields)
        self.batch_characters += record.characters
        location = record.location
        assert location.record is not None
        assert location.line_start is not None and location.line_end is not None
        self.locators.append(
            (
                location.record,
                location.record,
                location.line_start,
                location.line_end,
                self.rows,
                record.physically_blank,
            )
        )

    def _flush(self) -> None:
        self.value_batches.append(pl.DataFrame(self.values, schema=self.value_schema, orient="row"))
        self.lineage_batches.append(
            pl.DataFrame(self.locators, schema=_LINEAGE_SCHEMA, orient="row")
        )
        self.values.clear()
        self.locators.clear()
        self.batch_characters = 0

    def finish(self, ids: list[str]) -> tuple[pl.DataFrame, pl.DataFrame]:
        if self.values:
            self._flush()
        if not self.value_batches:
            return (
                pl.DataFrame(schema=dict.fromkeys(ids, pl.String)),
                pl.DataFrame(schema=_LINEAGE_SCHEMA),
            )
        return (
            pl.concat([batch.select(ids) for batch in self.value_batches], rechunk=False),
            pl.concat(self.lineage_batches, rechunk=False),
        )


def _build_dataset(
    identity: DatasetIdentity,
    effective: EffectiveDelimitedSettings,
    headers: tuple[str | None, ...],
    body: Iterator[Record],
    warnings: list[Diagnostic],
    limits: IngestionLimits,
) -> Dataset[EffectiveDelimitedSettings]:
    builder = _ColumnarBuilder(len(headers), limits) if headers else None
    first_blank: RecordLocation | None = None
    blank_count = 0
    for record in body:
        if record.physically_blank:
            if effective.requested.ignore_empty_rows:
                continue
            if builder is None:
                if blank_count >= limits.rows:
                    raise IngestionError(
                        Diagnostic(
                            "DATASET_LIMIT",
                            "The dataset exceeds the row budget. Use a smaller input.",
                            record.location,
                        )
                    )
                first_blank = first_blank or record.location
                blank_count += 1
                continue
        if builder is None:
            builder = _ColumnarBuilder(len(record.fields), limits)
            # A run of physical blanks is consecutive in both ordinal and line
            # coordinates. Store only the first location until a width exists.
            if first_blank is not None:
                assert first_blank.record is not None and first_blank.line_start is not None
                for offset in range(blank_count):
                    line = first_blank.line_start + offset
                    builder.append(
                        Record(
                            RecordLocation(first_blank.record + offset, line, line),
                            (),
                            True,
                            0,
                        )
                    )
        if not record.physically_blank and len(record.fields) != builder.width:
            raise _field_count_error(record, builder.width)
        if effective.requested.ignore_empty_rows and all(field is None for field in record.fields):
            continue
        builder.append(record)

    if builder is None:
        raise IngestionError(
            Diagnostic("NO_STRUCTURE", "The file contains no usable data or headers.")
        )
    columns = _descriptors(builder, headers)
    if not columns:
        raise IngestionError(
            Diagnostic("NO_STRUCTURE", "The file contains no usable data or headers.")
        )
    labels = Counter(column.label.casefold() for column in columns)
    if any(count > 1 for count in labels.values()):
        warnings.append(
            Diagnostic(
                "AMBIGUOUS_COLUMNS",
                "Column labels collide. Review the original column positions before mapping.",
            )
        )
    if builder.rows == 0:
        warnings.append(
            Diagnostic("HEADER_ONLY", "The dataset has a usable schema and zero data records.")
        )
    values, lineage = builder.finish([column.internal_id for column in columns])
    return Dataset(
        identity,
        effective,
        columns,
        values,
        lineage,
        tuple(replace(warning, side=identity.side) for warning in warnings),
    )


def _descriptors(
    builder: _ColumnarBuilder, headers: tuple[str | None, ...]
) -> tuple[ColumnDescriptor, ...]:
    columns = []
    for i, (column_id, populated) in enumerate(zip(builder.ids, builder.populated, strict=True)):
        original = headers[i] if i < len(headers) else None
        named = original is not None and bool(original.strip())
        if named or populated:
            label = original if named and original is not None else column_id
            columns.append(
                ColumnDescriptor(column_id, i + 1, label, not named, ValueKind.TEXT, original)
            )
    return tuple(columns)
