"""Exact comparison parameters and mapped-pair rule resolution."""

import re
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from fractions import Fraction
from typing import Annotated

from pydantic import BeforeValidator, Field, StrictBool, model_validator

from diffiq.domain.mapping import ColumnPair
from diffiq.domain.normalization import Override, SettingsModel, numeric_token


def threshold(value: object) -> Decimal:
    if isinstance(value, str) and (
        len(value) > 256
        or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?", value)
    ):
        raise ValueError("Enter a finite decimal threshold using decimal digits.")
    number = numeric_token(value)
    if number < 0:
        raise ValueError("Tolerance must be nonnegative.")
    return number


type Threshold = Annotated[Decimal, BeforeValidator(threshold)]


class RoundingMode(StrEnum):
    HALF_EVEN = "Half-even"
    HALF_AWAY = "Half-away-from-zero"


class Rounding(SettingsModel):
    scale: int = Field(ge=0, le=38, strict=True)
    convention: RoundingMode = RoundingMode.HALF_EVEN


class Combination(StrEnum):
    ANY = "ANY"
    ALL = "ALL"


class TemporalUnit(StrEnum):
    MILLISECONDS = "Milliseconds"
    SECONDS = "Seconds"
    MINUTES = "Minutes"
    HOURS = "Hours"
    DAYS = "Days"


MICROS_PER_DAY = 86_400_000_000
_MICROS = dict(
    zip(TemporalUnit, (1000, 10**6, 60 * 10**6, 3600 * 10**6, MICROS_PER_DAY), strict=True)
)


class TemporalTolerance(SettingsModel):
    amount: Threshold
    unit: TemporalUnit

    @property
    def micros(self) -> int:
        return int(Fraction(self.amount) * _MICROS[self.unit])

    @model_validator(mode="after")
    def exact_unit(self) -> "TemporalTolerance":
        if (Fraction(self.amount) * _MICROS[self.unit]).denominator != 1:
            raise ValueError("Datetime tolerance must be exactly representable in microseconds.")
        return self

    @property
    def whole_days(self) -> bool:
        return self.unit is TemporalUnit.DAYS and Fraction(self.amount).denominator == 1


class ComparisonRules(SettingsModel):
    rounding: Rounding | None = None
    absolute: Threshold | None = None
    relative: Threshold | None = None
    temporal: TemporalTolerance | None = None
    combination: Combination = Combination.ANY
    nulls_equal: StrictBool = True

    @property
    def numeric_tolerance(self) -> bool:
        return self.absolute is not None or self.relative is not None


class PairOverrides(SettingsModel):
    rounding: Override[Rounding] = Override[Rounding]()
    absolute: Override[Threshold] = Override[Threshold]()
    relative: Override[Threshold] = Override[Threshold]()
    temporal: Override[TemporalTolerance] = Override[TemporalTolerance]()
    combination: Combination | None = None
    nulls_equal: StrictBool | None = None


@dataclass(frozen=True, slots=True)
class PairRule:
    pair: ColumnPair
    overrides: PairOverrides


@dataclass(frozen=True, slots=True)
class RuleSettings:
    defaults: ComparisonRules = ComparisonRules()
    pairs: tuple[PairRule, ...] = ()

    def with_pair(self, pair: ColumnPair, overrides: PairOverrides) -> "RuleSettings":
        previous = next((item for item in self.pairs if item.pair == pair), None)
        if previous is not None and previous.overrides == overrides:
            return self
        others = tuple(item for item in self.pairs if item.pair != pair)
        return RuleSettings(
            self.defaults,
            others if overrides == PairOverrides() else (*others, PairRule(pair, overrides)),
        )


def resolve_rules(
    defaults: ComparisonRules,
    overrides: PairOverrides,
    *,
    kinds: tuple[str | None, str | None],
    key: bool,
    keyless: bool,
) -> ComparisonRules:
    if set(kinds) == {"date", "datetime"}:
        raise ValueError("Configure compatible R09 temporal types for the mapped pair.")
    known = any(kind is not None for kind in kinds)
    numeric = set(kinds) <= {"integer", "decimal", None}
    temporal = kinds[0] == kinds[1] and kinds[0] in {"date", "datetime"}
    if None in kinds:
        temporal = set(kinds) <= {"date", "datetime", None}
    # Global options are projected by type. An explicitly assigned incompatible option is a blocker.
    temporal_default = defaults.temporal if temporal and known else None
    rules = ComparisonRules(
        rounding=overrides.rounding.resolve(
            defaults.rounding if numeric and known and not key else None
        ),
        absolute=overrides.absolute.resolve(
            defaults.absolute if numeric and known and not key else None
        ),
        relative=overrides.relative.resolve(
            defaults.relative if numeric and known and not key else None
        ),
        temporal=overrides.temporal.resolve(temporal_default if not key else None),
        nulls_equal=defaults.nulls_equal
        if overrides.nulls_equal is None
        else overrides.nulls_equal,
        combination=overrides.combination or defaults.combination,
    )
    validate_rules(
        rules, numeric=numeric, temporal=temporal, date="date" in kinds, key=key, keyless=keyless
    )
    return rules


def validate_rules(
    rules: ComparisonRules,
    *,
    numeric: bool,
    temporal: bool,
    date: bool,
    key: bool = False,
    keyless: bool = False,
) -> None:
    if key and (rules.rounding or rules.numeric_tolerance or rules.temporal):
        raise ValueError("Remove rounding and tolerances from the reconciliation key.")
    if keyless and (rules.numeric_tolerance or rules.temporal or not rules.nulls_equal):
        raise ValueError("Keyless mode requires null equality and forbids tolerances.")
    if (rules.rounding or rules.numeric_tolerance) and not numeric:
        raise ValueError("Configure compatible numeric operands for rounding or numeric tolerance.")
    if rules.temporal and (not temporal or (date and not rules.temporal.whole_days)):
        raise ValueError(
            "Use compatible temporal operands and whole calendar days for Date tolerance."
        )
