"""Bounded upload inspection for delimited text candidates."""

from codecs import BOM_UTF16_BE, BOM_UTF16_LE, BOM_UTF32_BE, BOM_UTF32_LE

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


def inspect_delimited(content: bytes) -> tuple[Worksheet, ...]:
    sample = content[:_SAMPLE_BYTES]
    if sample.startswith(_BINARY_PREFIXES):
        raise SelectionError(
            "Upload a delimited text file. This file appears to use a binary format."
        )
    if sample.startswith((BOM_UTF32_BE, BOM_UTF32_LE, BOM_UTF16_BE, BOM_UTF16_LE)):
        return ()
    # A consistent zero-byte lane can be text in a wide encoding without a BOM.
    if b"\x00" in sample and not _could_be_wide_text(sample):
        raise SelectionError("Upload delimited text. This file appears to contain binary data.")
    controls = sum(byte < 32 and byte not in b"\x00\t\n\r" for byte in sample)
    if controls * 10 > len(sample):
        raise SelectionError("Upload delimited text. This file appears to contain binary data.")
    return ()


def _could_be_wide_text(sample: bytes) -> bool:
    if len(sample) < 4:
        return False
    return any(lane and not any(lane) for lane in (sample[::2], sample[1::2]))
