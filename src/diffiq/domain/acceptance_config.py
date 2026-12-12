"""Immutable acceptance settings, including dormant and omitted thresholds."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class AcceptanceMode(StrEnum):
    INFORMATIONAL = "Informational"
    STRICT = "Strict"
    CONFIGURABLE = "Configurable"


@dataclass(frozen=True, slots=True)
class AcceptanceConfig:
    mode: AcceptanceMode = AcceptanceMode.INFORMATIONAL
    minimum_overall: Decimal | None = None
    maximum_mismatches: int | None = None
    maximum_source_only: int | None = None
    maximum_target_only: int | None = None
    allow_quality_exclusions: bool = False

    def validate(self, *, keyless: bool) -> None:
        if not isinstance(self.mode, AcceptanceMode):
            raise ValueError("Choose a supported acceptance mode.")
        if self.mode is not AcceptanceMode.CONFIGURABLE:
            return
        if type(self.allow_quality_exclusions) is not bool:
            raise ValueError("Choose whether to allow data-quality exclusions.")
        minimum = self.minimum_overall
        if minimum is not None and (
            not isinstance(minimum, Decimal) or not minimum.is_finite() or not 0 <= minimum <= 100
        ):
            raise ValueError("Minimum overall match percentage must be between 0 and 100.")
        thresholds = {
            "Maximum source-only count": self.maximum_source_only,
            "Maximum target-only count": self.maximum_target_only,
        }
        if not keyless:
            thresholds["Maximum mismatched pairs"] = self.maximum_mismatches
        for label, value in thresholds.items():
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError(f"{label} must be a nonnegative whole number.")
