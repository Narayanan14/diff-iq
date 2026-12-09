"""Version-bound normalization settings and per-operation resolution (R09)."""

import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import timedelta, timezone, tzinfo
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from functools import lru_cache
from importlib.resources import files
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from diffiq.domain.dataset import ValueKind
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.sources import Side

Token = Annotated[str, Field(max_length=256)]
MAX_COLUMNS = 1024
MAX_NUMBER_TEXT = 256
MAX_NUMBER_EXPONENT = 128


def exact_decimal(number: Decimal) -> Decimal:
    sign, digits, exponent = number.as_tuple()
    if not isinstance(exponent, int):
        raise ValueError("Non-finite numbers are unsupported.")
    if not number:
        return Decimal(0)
    end = len(digits)
    while digits[end - 1] == 0:
        end -= 1
    exponent += len(digits) - end
    if max(end, end + exponent, -exponent) > 38:
        raise ValueError("Number exceeds the exact 38-digit domain.")
    return Decimal((sign, digits[:end], exponent))


def numeric_token(value: object) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("Enter an exact number using decimal text or an integer.")
    if len(str(value)) > MAX_NUMBER_TEXT:
        raise ValueError("Numeric token exceeds the supported length.")
    try:
        return exact_decimal(Decimal(value))
    except InvalidOperation:
        raise ValueError("Invalid numeric token.") from None


type NumericToken = Annotated[Decimal, BeforeValidator(numeric_token)]


class SettingsModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)


class UnicodeForm(StrEnum):
    NFC = "NFC"
    NFD = "NFD"
    NFKC = "NFKC"
    NFKD = "NFKD"


class Case(StrEnum):
    UPPER = "Uppercase"
    LOWER = "Lowercase"
    FOLD = "Casefold"


class Whitespace(StrEnum):
    COLLAPSE = "Collapse"
    REMOVE = "Remove"


class Action(StrEnum):
    INHERIT = "Inherit"
    OVERRIDE = "Override"
    DISABLE = "Disable"


class Override[T](SettingsModel):
    action: Action = Action.INHERIT
    value: T | None = None

    @model_validator(mode="after")
    def validate_action(self) -> "Override[T]":
        if (self.action is Action.OVERRIDE) != (self.value is not None):
            raise ValueError("Supply an operation value only for Override.")
        return self

    def resolve(self, default: T | None) -> T | None:
        if self.action is Action.INHERIT:
            return default
        return self.value


class NullRules(SettingsModel):
    literals: tuple[Token, ...] = Field(default=(), max_length=64)
    empty: bool = False
    whitespace_only: bool = False
    transformed: bool = False


class Grouping(StrEnum):
    WESTERN = "Western"
    INDIAN = "Indian"


class NumericRules(SettingsModel):
    target: Literal["Integer", "Decimal"]
    decimal: Annotated[str, Field(min_length=1, max_length=1)] = "."
    separator: Annotated[str, Field(min_length=1, max_length=1)] | None = None
    grouping: Grouping = Grouping.WESTERN
    scientific: bool = False

    @model_validator(mode="after")
    def validate_separators(self) -> "NumericRules":
        if (
            self.separator == self.decimal
            or self.decimal.isspace()
            or any(
                ch in "+-eE" or ch.isalnum() or unicodedata.category(ch).startswith("C")
                for ch in (self.decimal, self.separator)
                if ch is not None
            )
        ):
            raise ValueError(
                "Choose distinct numeric separators outside digits, signs and exponents."
            )
        return self


@lru_cache(maxsize=128)
def timezone_choice(value: str) -> tzinfo:
    if re.fullmatch(r"[+-](?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        minutes = int(value[1:3]) * 60 + int(value[4:])
        return timezone(timedelta(minutes=-minutes if value[0] == "-" else minutes))
    parts = value.split("/")
    if not all(re.fullmatch(r"[A-Za-z0-9_+-]+", part) for part in parts):
        raise ValueError("Use an IANA timezone or a signed HH:MM offset.")
    try:
        with files("tzdata.zoneinfo").joinpath(*parts).open("rb") as data:
            return ZoneInfo.from_file(data, key=value)
    except (ValueError, OSError):
        raise ValueError("Use an IANA timezone or a signed HH:MM offset.") from None


class TemporalRules(SettingsModel):
    target: Literal["Date", "Datetime"]
    format: Annotated[str, Field(min_length=1, max_length=80)] | None = None
    source_zone: Annotated[str, Field(max_length=80)] | None = None
    target_zone: Annotated[str, Field(max_length=80)] = "UTC"
    as_instant: bool = False

    @model_validator(mode="after")
    def validate_format_and_zones(self) -> "TemporalRules":
        if self.format is not None:
            tokens = re.findall(r"%([A-Za-z%])", self.format)
            directives = [token for token in tokens if token != "%"]
            time = set(directives) & {"H", "M", "S", "f", "z"}
            if (
                not {"Y", "m", "d"} <= set(directives)
                or set(directives) - set("YmdHMSfz")
                or len(set(directives)) != len(directives)
                or (time and not {"H", "M"} <= time)
                or ("f" in time and "S" not in time)
                or "%" in re.sub(r"%[A-Za-z%]", "", self.format)
            ):
                raise ValueError(
                    "Use numeric year, month and day, with a complete optional time and offset."
                )
        if self.source_zone is not None:
            timezone_choice(self.source_zone)
        timezone_choice(self.target_zone)
        return self


class BooleanPreset(StrEnum):
    STANDARD = "Standard Boolean"
    BINARY = "Binary"
    YES_NO = "Yes/No"
    Y_N = "Y/N"
    CUSTOM = "Custom"


_PRESETS = {
    BooleanPreset.STANDARD: ("true", "false"),
    BooleanPreset.BINARY: ("1", "0"),
    BooleanPreset.YES_NO: ("yes", "no"),
    BooleanPreset.Y_N: ("y", "n"),
}


class BooleanRules(SettingsModel):
    target: Literal["Boolean"] = "Boolean"
    preset: BooleanPreset = BooleanPreset.CUSTOM
    true_tokens: tuple[Token, ...] = Field(default=(), max_length=64)
    false_tokens: tuple[Token, ...] = Field(default=(), max_length=64)
    ignore_case: bool = False
    true_numbers: tuple[NumericToken, ...] = Field(default=(), max_length=64)
    false_numbers: tuple[NumericToken, ...] = Field(default=(), max_length=64)

    @model_validator(mode="after")
    def validate_numbers(self) -> "BooleanRules":
        if set(self.true_numbers) & set(self.false_numbers):
            raise ValueError("True and false numeric mappings must be disjoint.")
        return self


type Conversion = Annotated[
    NumericRules | TemporalRules | BooleanRules, Field(discriminator="target")
]


class GlobalRules(SettingsModel):
    unicode: UnicodeForm | None = None
    trim: bool = False
    whitespace: Whitespace | None = None
    case: Case | None = None
    nulls: NullRules | None = None


class ColumnRules(SettingsModel):
    unicode: Override[UnicodeForm] = Override[UnicodeForm]()
    trim: Override[bool] = Override[bool]()
    whitespace: Override[Whitespace] = Override[Whitespace]()
    case: Override[Case] = Override[Case]()
    nulls: Override[NullRules] = Override[NullRules]()
    conversion: Conversion | None = None


class Role(StrEnum):
    COMPARISON = "Ordinary comparison"
    KEY = "Reconciliation key"
    DEDUP_KEY = "Deduplication key"
    ORDER = "Ordering column"


@dataclass(frozen=True, slots=True)
class ColumnRule:
    side: Side
    column: ColumnBinding
    rules: ColumnRules


@dataclass(frozen=True, slots=True)
class NormalizationSettings:
    defaults: GlobalRules = GlobalRules()
    overrides: tuple[ColumnRule, ...] = ()

    def with_column(
        self, side: Side, column: ColumnBinding, rules: ColumnRules
    ) -> "NormalizationSettings":
        previous = next(
            (item for item in self.overrides if item.side is side and item.column == column), None
        )
        if previous is not None and previous.rules == rules:
            return self
        entries = tuple(
            item for item in self.overrides if (item.side, item.column) != (side, column)
        )
        if rules != ColumnRules():
            if len(entries) >= MAX_COLUMNS:
                raise ValueError("Too many normalization column overrides.")
            entries = (*entries, ColumnRule(side, column, rules))
        return replace(self, overrides=entries)


@dataclass(frozen=True, slots=True)
class EffectiveRule:
    column: ColumnBinding
    roles: tuple[Role, ...]
    string: GlobalRules
    conversion: Conversion | None = None

    @property
    def changes_values(self) -> bool:
        return self.string != GlobalRules() or self.conversion is not None


def transform_text(text: str, rules: GlobalRules) -> str:
    if rules.unicode:
        text = unicodedata.normalize(rules.unicode.value, text)
    if rules.trim:
        text = text.strip()
    if rules.whitespace is Whitespace.COLLAPSE:
        text = re.sub(r"\s+", " ", text)
    elif rules.whitespace is Whitespace.REMOVE:
        text = re.sub(r"\s+", "", text)
    if rules.case is Case.UPPER:
        return text.upper()
    if rules.case is Case.LOWER:
        return text.lower()
    if rules.case is Case.FOLD:
        return text.casefold()
    return text


def boolean_token(text: str, config: BooleanRules) -> str:
    return text.casefold() if config.ignore_case else text


def boolean_tokens(
    config: BooleanRules, string: GlobalRules
) -> tuple[frozenset[str], frozenset[str]]:
    preset = _PRESETS.get(config.preset)
    true = (*config.true_tokens, preset[0]) if preset else config.true_tokens
    false = (*config.false_tokens, preset[1]) if preset else config.false_tokens
    return tuple_as_tokens(true, config, string), tuple_as_tokens(false, config, string)


def tuple_as_tokens(
    values: tuple[str, ...], config: BooleanRules, rules: GlobalRules
) -> frozenset[str]:
    return frozenset(boolean_token(transform_text(value, rules), config) for value in values)


def resolve_rule(
    settings: NormalizationSettings,
    side: Side,
    column: ColumnBinding,
    raw_kind: ValueKind | None,
    roles: tuple[Role, ...],
) -> EffectiveRule:
    override = next(
        (item.rules for item in settings.overrides if item.side is side and item.column == column),
        ColumnRules(),
    )
    if not roles:
        return EffectiveRule(column, (), GlobalRules())
    compatible = raw_kind in (None, ValueKind.TEXT, ValueKind.FORMULA_TEXT)
    defaults = settings.defaults if compatible else GlobalRules()
    rules = GlobalRules(
        unicode=override.unicode.resolve(defaults.unicode),
        trim=bool(override.trim.resolve(defaults.trim)),
        whitespace=override.whitespace.resolve(defaults.whitespace),
        case=override.case.resolve(defaults.case),
        nulls=override.nulls.resolve(defaults.nulls),
    )
    if not compatible and rules != GlobalRules():
        raise ValueError("Text and null-token operations require original text values.")
    if isinstance(override.conversion, BooleanRules):
        yes, no = boolean_tokens(override.conversion, rules)
        if yes & no:
            raise ValueError(
                "True and false tokens overlap under the effective normalization rules."
            )
    return EffectiveRule(column, roles, rules, override.conversion)
