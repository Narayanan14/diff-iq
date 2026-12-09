"""Exact, bounded scalar conversions used by R09 preparation."""

import re
from datetime import UTC, date, datetime, timedelta, tzinfo
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from diffiq.domain.dataset import ValueKind
from diffiq.domain.normalization import (
    MAX_NUMBER_EXPONENT,
    MAX_NUMBER_TEXT,
    Grouping,
    NumericRules,
    TemporalRules,
    exact_decimal,
    timezone_choice,
)

_DIGITS = re.compile(r"[0-9]+")
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?")
_ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_ISO_TIME = re.compile(
    r"(?P<base>[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}"
    r"(?::[0-9]{2})?)(?:\.(?P<fraction>[0-9]+))?(?P<offset>Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])?"
)
_MICROSECONDS_PER_DAY = 86_400_000_000
MAX_TEMPORAL_TEXT = 128


class ConversionIssue(ValueError):
    """Stable sanitized reason codes for value-level failures."""


def _digits(value: str) -> bool:
    return _DIGITS.fullmatch(value) is not None


def _remove_grouping(value: str, separator: str, grouping: Grouping) -> str:
    groups = value.split(separator)
    inner = 2 if grouping is Grouping.INDIAN else 3
    if (
        not all(_digits(group) for group in groups)
        or not 1 <= len(groups[0]) <= inner
        or len(groups[-1]) != 3
        or any(len(group) != inner for group in groups[1:-1])
    ):
        raise ConversionIssue("INVALID_NUMERIC_GROUPING")
    return "".join(groups)


def _bounded_decimal(text: str) -> Decimal:
    if re.fullmatch(r"[+-]?(?:s?nan|inf(?:inity)?)", text, flags=re.IGNORECASE):
        raise ConversionIssue("NONFINITE_NUMBER")
    if len(text) > MAX_NUMBER_TEXT:
        raise ConversionIssue("NUMERIC_LEXEME_LIMIT")
    if _NUMBER.fullmatch(text) is None:
        raise ConversionIssue("INVALID_NUMERIC_SYNTAX")
    _, sep, exponent = text.lower().partition("e")
    if sep and abs(int(exponent)) > MAX_NUMBER_EXPONENT:
        raise ConversionIssue("NUMERIC_EXPONENT_LIMIT")
    try:
        return exact_decimal(Decimal(text))
    except (InvalidOperation, ValueError):
        raise ConversionIssue("NUMERIC_OUT_OF_RANGE") from None


def numeric_value(text: str, rules: NumericRules, *, native: bool) -> Decimal:
    if not native:
        if len(text) > MAX_NUMBER_TEXT:
            raise ConversionIssue("NUMERIC_LEXEME_LIMIT")
        if re.fullmatch(r"[+-]?(?:s?nan|inf(?:inity)?)", text, flags=re.IGNORECASE):
            raise ConversionIssue("NONFINITE_NUMBER")
        coefficient, marker, exponent = text.lower().partition("e")
        if marker and not rules.scientific:
            raise ConversionIssue("SCIENTIFIC_NOT_ENABLED")
        left, decimal, right = coefficient.partition(rules.decimal)
        sign = left[0] if left.startswith(("+", "-")) else ""
        left = left[len(sign) :]
        if rules.separator is not None and rules.separator in left:
            left = _remove_grouping(left, rules.separator, rules.grouping)
        if (left and not _digits(left)) or (right and not _digits(right)):
            raise ConversionIssue("INVALID_NUMERIC_SYNTAX")
        text = (
            sign + left + ("." + right if decimal else "") + (marker + exponent if marker else "")
        )
    value = _bounded_decimal(text)
    if rules.target == "Integer" and value != value.to_integral_value():
        raise ConversionIssue("NONINTEGRAL_NUMBER")
    return value


def _iso_value(text: str) -> date | datetime:
    if _ISO_DATE.fullmatch(text):
        return date.fromisoformat(text)
    parsed = _ISO_TIME.fullmatch(text)
    if parsed is None:
        raise ValueError
    fraction = parsed["fraction"] or ""
    if fraction and parsed["base"].count(":") != 2:
        raise ValueError
    if fraction[6:].rstrip("0"):
        raise ConversionIssue("TEMPORAL_PRECISION")
    value = parsed["base"]
    if fraction:
        value += "." + fraction[:6]
    return datetime.fromisoformat(value + (parsed["offset"] or ""))


def _parse_text(text: str, explicit: str | None) -> tuple[date | datetime, str]:
    if len(text) > MAX_TEMPORAL_TEXT:
        raise ConversionIssue("TEMPORAL_LEXEME_LIMIT")
    if explicit is not None:
        try:
            stamp = datetime.strptime(text, explicit)
        except ValueError:
            raise ConversionIssue("EXPLICIT_FORMAT_MISMATCH") from None
        return (stamp if "%H" in explicit else stamp.date()), explicit
    try:
        value = _iso_value(text)
        if isinstance(value, datetime):
            offset = "with offset" if value.tzinfo else "local"
            return value, f"ISO datetime ({offset})"
        return value, "ISO date"
    except ConversionIssue:
        raise
    except ValueError:
        pass
    found: dict[date, str] = {}
    for template in ("%d/%m/%Y", "%m/%d/%Y"):
        if re.fullmatch(r"[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}", text):
            try:
                found.setdefault(datetime.strptime(text, template).date(), template)
            except ValueError:
                continue
    if len(found) > 1:
        raise ConversionIssue("AMBIGUOUS_TEMPORAL_FORMAT")
    if not found:
        raise ConversionIssue("UNSUPPORTED_TEMPORAL_FORMAT")
    return next(iter(found.items()))


def _excel_temporal(text: str, kind: ValueKind, storage: str, epoch: str) -> date | datetime:
    if storage == "d":
        return _iso_value(text)
    if len(text) > MAX_NUMBER_TEXT:
        raise ConversionIssue("TEMPORAL_LEXEME_LIMIT")
    serial = Decimal(text)
    if not serial.is_finite() or serial.copy_abs() > 4_000_000:
        raise ConversionIssue("TEMPORAL_OUT_OF_RANGE")
    exponent = serial.as_tuple().exponent
    if not isinstance(exponent, int) or abs(exponent) > MAX_NUMBER_EXPONENT:
        raise ConversionIssue("TEMPORAL_PRECISION")
    micros = Fraction(serial) * _MICROSECONDS_PER_DAY
    if micros.denominator != 1:
        raise ConversionIssue("TEMPORAL_PRECISION")
    base = datetime(1904, 1, 1) if epoch == "1904" else datetime(1899, 12, 31)
    if epoch == "1900" and 60 <= serial < 61:
        raise ConversionIssue("EXCEL_FICTITIOUS_DATE")
    extra = 1 if epoch == "1900" and serial >= 61 else 0
    result = base + timedelta(microseconds=int(micros), days=-extra)
    if kind is ValueKind.DATE and result.time() == datetime.min.time():
        return result.date()
    return result


def _localize(value: datetime, zone: tzinfo) -> datetime:
    instants = set()
    for fold in (0, 1):
        candidate = value.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        if candidate.astimezone(zone).replace(tzinfo=None) == value:
            instants.add(candidate)
    if not instants:
        raise ConversionIssue("NONEXISTENT_LOCAL_TIME")
    if len(instants) != 1:
        raise ConversionIssue("AMBIGUOUS_LOCAL_TIME")
    return instants.pop()


def temporal_value(
    text: str, rules: TemporalRules, kind: ValueKind, storage: str, epoch: str
) -> tuple[date | datetime, str]:
    try:
        if kind in (ValueKind.DATE, ValueKind.DATETIME):
            value, grammar = _excel_temporal(text, kind, storage, epoch), "Excel native"
        elif kind in (ValueKind.TEXT, ValueKind.FORMULA_TEXT):
            value, grammar = _parse_text(text, rules.format)
        else:
            raise ConversionIssue("UNSUPPORTED_INPUT_KIND")
        if (
            isinstance(value, datetime)
            or rules.target == "Datetime"
            or rules.as_instant
            or rules.source_zone
        ):
            stamp = (
                value
                if isinstance(value, datetime)
                else datetime.combine(value, datetime.min.time())
            )
            if stamp.tzinfo is None and (rules.as_instant or rules.source_zone):
                if rules.source_zone is None:
                    raise ConversionIssue("SOURCE_TIMEZONE_REQUIRED")
                stamp = _localize(stamp, timezone_choice(rules.source_zone))
            if stamp.tzinfo is not None:
                stamp = stamp.astimezone(timezone_choice(rules.target_zone))
            value = stamp.date() if rules.target == "Date" else stamp
        return value, grammar
    except ConversionIssue:
        raise
    except (InvalidOperation, OverflowError, ValueError):
        raise ConversionIssue("TEMPORAL_OUT_OF_RANGE") from None
