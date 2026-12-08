"""Bounded upload inspection for delimited text candidates."""

from codecs import BOM_UTF16_BE, BOM_UTF16_LE, BOM_UTF32_BE, BOM_UTF32_LE, getincrementaldecoder

from diffiq.services.dataset_selection import SelectionError, Worksheet

_SAMPLE_BYTES = 8192
_BINARY_PREFIXES = (
    b"PK\x03\x04",
    b"PK\x05\x06",
    b"\xd0\xcf\x11\xe0",
    b"\x7fELF",
    b"%PDF-",
    b"\x89PNG",
    b"\xff\xd8\xff",
    b"\x1f\x8b",
)


def has_binary_signature(content: bytes) -> bool:
    return content.startswith(_BINARY_PREFIXES)


def inspect_delimited(content: bytes) -> tuple[Worksheet, ...]:
    if has_binary_signature(content):
        raise SelectionError(
            "Upload a delimited text file. This file appears to use a binary format."
        )
    sample = content[:_SAMPLE_BYTES]
    if sample.startswith((BOM_UTF32_BE, BOM_UTF32_LE, BOM_UTF16_BE, BOM_UTF16_LE)):
        return ()
    controls = sum(byte < 32 and byte not in b"\x00\t\n\r" for byte in sample)
    if (b"\x00" in sample or controls * 10 > len(sample)) and not _could_be_wide_text(
        sample, final=len(content) <= _SAMPLE_BYTES
    ):
        raise SelectionError("Upload delimited text. This file appears to contain binary data.")
    return ()


def _could_be_wide_text(sample: bytes, *, final: bool) -> bool:
    # Validate only a bounded prefix. A valid candidate admits selection but
    # does not select an encoding or replace strict full-file decoding.
    for encoding in ("utf-32-le", "utf-32-be", "utf-16-le", "utf-16-be"):
        try:
            text = getincrementaldecoder(encoding)("strict").decode(sample, final=final)
        except UnicodeError:
            continue
        if text and all(char.isprintable() or char in "\t\r\n" for char in text):
            return True
    return False
