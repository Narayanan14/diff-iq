"""Physical encodings shared by local report adapters."""

import io
import json
from collections.abc import Callable, Iterator
from dataclasses import fields, is_dataclass
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from diffiq.domain.dataset import ValueKind
from diffiq.domain.profiling import OriginalValue
from diffiq.domain.result_metrics import Metric, RecordMetrics
from diffiq.services.export_projection import SectionPreview
from diffiq.services.export_service import (
    ExportFailure,
    ExportLimits,
    ExportRejected,
    ReportInput,
    WriterEstimate,
)
from diffiq.services.export_settings import ReportSection

MIB = 1024 * 1024
SAFE_INTEGER = 2**53 - 1


def reserve(files: int, *, working: int) -> WriterEstimate:
    """Reserve provisional staging headroom. The sink meters the actual output."""
    limits = ExportLimits()
    return WriterEstimate(
        working,
        min(files * limits.artifact_bytes, limits.bundle_bytes),
        limits.artifact_bytes,
        files,
    )


def typed(kind: str, value: object) -> dict[str, object]:
    return {"$type": kind, "value": value}


def original_value(item: OriginalValue | None) -> object:
    if item is None:
        return None
    kind, value = item.kind, item.value
    if kind is ValueKind.DECIMAL:
        return Decimal(str(value))
    if kind is ValueKind.INTEGER:
        return int(str(value))
    if kind in (ValueKind.TEXT, ValueKind.BOOLEAN):
        return value
    return typed(kind.value, value)


def exact(value: object) -> Any:
    """Encode only report contracts and their value types, with no string fallback."""
    if isinstance(value, Enum):
        return exact(value.value)
    if isinstance(value, Metric):
        output: dict[str, object] = {"status": value.state}
        if value.value is not None:
            if isinstance(value.value, Fraction):
                output["value"] = float(value.value)
                output["exact"] = exact(value.value)
            else:
                output["value"] = exact(value.value)
        if value.reason is not None:
            output["reason"] = value.reason
        if value.denominator is not None:
            output.update(numerator=value.numerator, denominator=value.denominator)
        return output
    if isinstance(value, OriginalValue):
        return exact(original_value(value))
    if isinstance(value, Fraction):
        return typed("rational", [str(value.numerator), str(value.denominator)])
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("A decimal is non-finite.")
        return typed("decimal", str(value))
    if isinstance(value, (datetime, date, time)):
        return typed(type(value).__name__, value.isoformat())
    if isinstance(value, UUID):
        return str(value)
    if value is None or isinstance(value, (str, bool, float)):
        return value
    if isinstance(value, int):
        return value if abs(value) <= SAFE_INTEGER else typed("integer", str(value))
    if isinstance(value, (list, tuple, frozenset)):
        return [exact(item) for item in (sorted(value) if isinstance(value, frozenset) else value)]
    if isinstance(value, dict) and all(isinstance(key, str) for key in value):
        return {key: exact(item) for key, item in value.items()}
    if isinstance(value, BaseModel):
        return exact(value.model_dump(mode="python"))
    if is_dataclass(value) and not isinstance(value, type):
        output = {field.name: exact(getattr(value, field.name)) for field in fields(value)}
        if isinstance(value, RecordMetrics):
            output["overall_unmatched_rate"] = exact(value.overall_unmatched_rate)
        return output
    raise TypeError("Unsupported report contract value.")


def dump(value: object, *, pretty: bool = False) -> str:
    try:
        return json.dumps(
            exact(value),
            ensure_ascii=False,
            allow_nan=False,
            indent=2 if pretty else None,
            separators=None if pretty else (",", ":"),
        )
    except (ValueError, TypeError, OverflowError):
        raise ExportRejected(
            ExportFailure.WRITE_FAILED, "The report contains a value that cannot be encoded safely."
        ) from None


def rows(
    report: ReportInput, section: ReportSection, *, contributors: bool = False
) -> Iterator[object]:
    for batch in report.batches(section, contributors=contributors, batch_size=8):
        yield from batch


def coverage(item: SectionPreview) -> dict[str, object]:
    def counts(part: Any) -> dict[str, object]:
        return {
            "available": part.available,
            "filtered": part.filtered,
            "selected": part.selected,
            "excluded": part.excluded,
            "limit": part.limit,
            "percentage": part.percentage,
        }

    return {
        "section": item.section,
        "entries": counts(item.entries),
        "contributors": counts(item.contributors) if item.contributors is not None else None,
        "query": item.query,
    }


def identity(report: ReportInput) -> dict[str, object]:
    return {"generation_id": report.generation_id, "generated_at": report.generated_at}


def invalid() -> ExportRejected:
    return ExportRejected(
        ExportFailure.INVALID_ARTIFACT, "The generated report failed its format or coverage checks."
    )


class SequentialOutput(io.RawIOBase):
    """Non-seekable ZIP output with metered writes and no second archive buffer."""

    def __init__(self, write: Callable[[bytes], None]) -> None:
        super().__init__()
        self._emit = write
        self._position = 0
        self._failed = False

    def writable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._position

    def write(self, buffer: Any) -> int:
        # ZIP finalization can attempt more writes after the first failure.
        # Keep them from masking the original resource rejection.
        if not self._failed:
            try:
                self._emit(bytes(buffer))
            except BaseException:
                self._failed = True
                raise
        self._position += len(buffer)
        return len(buffer)
