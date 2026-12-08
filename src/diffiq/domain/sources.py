"""Source identities shared across application operations."""

from enum import StrEnum


class Side(StrEnum):
    SOURCE = "Source"
    TARGET = "Target"


class SourceFormat(StrEnum):
    EXCEL = "Excel workbook"
    DELIMITED = "Delimited text"
