"""Strict BOM resolution and incremental decoding for delimited data."""

import codecs
from collections.abc import Iterator
from dataclasses import dataclass

from diffiq.domain.dataset import Diagnostic
from diffiq.services.ingestion_contracts import Encoding, IngestionError

_BOMS = (
    (codecs.BOM_UTF32_LE, Encoding.UTF32_LE),
    (codecs.BOM_UTF32_BE, Encoding.UTF32_BE),
    (codecs.BOM_UTF8, Encoding.UTF8_BOM),
    (codecs.BOM_UTF16_LE, Encoding.UTF16_LE),
    (codecs.BOM_UTF16_BE, Encoding.UTF16_BE),
)


@dataclass(frozen=True, slots=True)
class Decoding:
    encoding: Encoding
    bom: Encoding | None
    offset: int

    @property
    def codec(self) -> str:
        # The marker was handled at resolution. A later literal BOM is data.
        return Encoding.UTF8 if self.encoding is Encoding.UTF8_BOM else self.encoding


def resolve_decoding(content: bytes, explicit: Encoding | None) -> Decoding:
    for marker, encoding in _BOMS:
        if content.startswith(marker):
            if explicit not in (None, encoding) and not (
                encoding is Encoding.UTF8_BOM and explicit is Encoding.UTF8
            ):
                raise IngestionError(
                    Diagnostic(
                        "BOM_CONFLICT",
                        f"The file begins with a {encoding.value} byte-order mark. "
                        "Use the matching encoding or select automatic BOM handling.",
                    )
                )
            return Decoding(encoding, encoding, len(marker))
    return Decoding(explicit or Encoding.UTF8, None, 0)


def decoded_chunks(content: bytes, decoding: Decoding, chunk_bytes: int) -> Iterator[str]:
    decoder = codecs.getincrementaldecoder(decoding.codec)(errors="strict")
    offset = decoding.offset
    while offset < len(content):
        pending = len(decoder.getstate()[0])
        chunk = content[offset : offset + chunk_bytes]
        try:
            yield decoder.decode(chunk)
        except UnicodeDecodeError as error:
            raise _invalid_bytes(decoding, offset - pending + error.start + 1) from None
        offset += len(chunk)
    pending = len(decoder.getstate()[0])
    try:
        yield decoder.decode(b"", final=True)
    except UnicodeDecodeError as error:
        raise _invalid_bytes(decoding, offset - pending + error.start + 1) from None


def _invalid_bytes(decoding: Decoding, byte_position: int) -> IngestionError:
    return IngestionError(
        Diagnostic(
            "INVALID_ENCODING",
            f"Invalid {decoding.encoding.value} bytes at byte {byte_position:,}. "
            "Select the file's encoding or replace the file.",
        )
    )
