"""Deterministic cell rules and independent matching inputs for R10."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from fractions import Fraction

from diffiq.domain.comparison_operands import TEMPORAL, ComparisonOperand, Domain, SemanticValue
from diffiq.domain.comparison_rules import (
    MICROS_PER_DAY,
    Combination,
    ComparisonRules,
    Rounding,
    RoundingMode,
    validate_rules,
)
from diffiq.domain.normalization_prepare import CellState


class Outcome(StrEnum):
    EXACT = "EXACT_MATCH"
    NORMALIZED = "NORMALIZED_MATCH"
    ROUNDED = "ROUNDED_MATCH"
    TOLERANCE = "TOLERANCE_MATCH"
    NULL = "NULL_MATCH"
    VALUE_MISMATCH = "VALUE_MISMATCH"
    NULL_MISMATCH = "NULL_MISMATCH"
    ERROR = "CONVERSION_ERROR"


@dataclass(frozen=True, slots=True)
class RuleResult:
    source: ComparisonOperand
    target: ComparisonOperand
    rules: ComparisonRules
    outcome: Outcome
    explanation: str
    difference: Fraction | None = None
    relative_percent: Fraction | None = None
    rounded: tuple[Decimal, Decimal] | None = None
    difference_unit: str | None = None
    normalized_null: bool = False
    checks: tuple[tuple[str, bool], ...] = ()

    @property
    def signed_difference(self) -> Fraction | None:
        left, right = self.source.normalized, self.target.normalized
        if (
            self.outcome is Outcome.ERROR
            or left is None
            or right is None
            or left.domain is not right.domain
            or not isinstance(left.value, Fraction)
            or not isinstance(right.value, Fraction)
        ):
            return None
        delta = right.value - left.value
        if left.domain in (Domain.TIME, Domain.DURATION, Domain.EXCEL_LEAP_DAY):
            return delta * MICROS_PER_DAY
        return delta

    @property
    def signed_percent(self) -> Fraction | None:
        left, delta = self.source.normalized, self.signed_difference
        if left is None or left.domain is not Domain.NUMBER or delta is None:
            return None
        assert isinstance(left.value, Fraction)
        return 100 * delta / abs(left.value) if left.value else (None if delta else Fraction())


def rounded_number(value: Fraction, rounding: Rounding) -> Decimal:
    magnitude, remainder = divmod(abs(value.numerator) * 10**rounding.scale, value.denominator)
    twice = remainder * 2
    if twice > value.denominator or (
        twice == value.denominator
        and (rounding.convention is RoundingMode.HALF_AWAY or magnitude % 2)
    ):
        magnitude += 1
    return Decimal(
        (int(value < 0 and magnitude != 0), tuple(map(int, str(magnitude))), -rounding.scale)
    )


def reconciliation_key(value: ComparisonOperand) -> SemanticValue | None:
    return None if value.failed else value.normalized


def identical_first(value: ComparisonOperand, *, nulls_equal: bool) -> SemanticValue | None:
    if value.failed:
        return None
    return value.normalized or (SemanticValue(Domain.NULL, "") if nulls_equal else None)


def keyless_signature(value: ComparisonOperand, rules: ComparisonRules) -> SemanticValue | None:
    item = value.normalized
    validate_rules(
        rules,
        numeric=item is None or item.domain is Domain.NUMBER,
        temporal=False,
        date=False,
        keyless=True,
    )
    if value.failed:
        return None
    if item is not None and rules.rounding and isinstance(item.value, Fraction):
        return SemanticValue(item.domain, Fraction(rounded_number(item.value, rules.rounding)))
    return item or SemanticValue(Domain.NULL, "")


def evaluate(
    source: ComparisonOperand, target: ComparisonOperand, rules: ComparisonRules
) -> RuleResult:
    """Evaluate one already established pair of ordinary values."""
    return _rule_result(source, target, rules)


def explain(
    source: ComparisonOperand, target: ComparisonOperand, rules: ComparisonRules, outcome: Outcome
) -> RuleResult:
    """Derive display facts for the already stored primary cell outcome."""
    return _rule_result(source, target, rules, stored=outcome)


def _rule_result(
    source: ComparisonOperand,
    target: ComparisonOperand,
    rules: ComparisonRules,
    *,
    stored: Outcome | None = None,
) -> RuleResult:
    if source.failed or target.failed:
        return RuleResult(
            source,
            target,
            rules,
            stored or Outcome.ERROR,
            "An applicable operand failed preparation.",
        )
    left, right = source.normalized, target.normalized
    if left is None or right is None:
        if stored is Outcome.NULL or (
            stored is None and left is None and right is None and rules.nulls_equal
        ):
            normalized = CellState.NORMALIZED_NULL in (source.state, target.state)
            reason = (
                "At least one null came from normalization."
                if normalized
                else "Both operands were originally null."
            )
            return RuleResult(
                source, target, rules, Outcome.NULL, reason, normalized_null=normalized
            )
        return RuleResult(
            source,
            target,
            rules,
            stored or Outcome.NULL_MISMATCH,
            "The applicable null equality condition failed.",
        )
    shared_domain = left.domain if left.domain is right.domain else None
    if shared_domain is None and left.domain in TEMPORAL and right.domain in TEMPORAL:
        raise ValueError(
            "Configure an explicit compatible R09 conversion for mixed temporal domains."
        )
    validate_rules(
        rules,
        numeric=shared_domain is Domain.NUMBER,
        temporal=shared_domain in TEMPORAL,
        date=shared_domain is Domain.DATE,
    )
    difference, relative, rounded, unit = None, None, None, None
    tolerance = False
    checks: list[tuple[str, bool]] = []
    if (
        shared_domain is not None
        and isinstance(left.value, Fraction)
        and isinstance(right.value, Fraction)
    ):
        difference = abs(right.value - left.value)
        if shared_domain is Domain.NUMBER:
            unit = "numeric"
            relative = 100 * difference / abs(left.value) if left.value else None
            if rules.absolute is not None:
                checks.append(("Absolute tolerance", difference <= Fraction(rules.absolute)))
            if rules.relative is not None:
                checks.append(
                    (
                        "Relative tolerance",
                        100 * difference <= Fraction(rules.relative) * abs(left.value)
                        if left.value
                        else right.value == 0,
                    )
                )
            if checks:
                tolerance = (
                    all(passed for _, passed in checks)
                    if rules.combination is Combination.ALL
                    else any(passed for _, passed in checks)
                )
            if rules.rounding:
                rounded = (
                    rounded_number(left.value, rules.rounding),
                    rounded_number(right.value, rules.rounding),
                )
        elif shared_domain in TEMPORAL:
            unit = "calendar days" if shared_domain is Domain.DATE else "microseconds"
            if rules.temporal:
                bound = (
                    Fraction(rules.temporal.amount)
                    if shared_domain is Domain.DATE
                    else rules.temporal.micros
                )
                tolerance = difference <= bound
                checks.append(("Temporal tolerance", tolerance))
        else:
            difference = None

    if stored is not None:
        outcome = stored
    elif (
        source.original_semantics is not None
        and source.original_semantics == target.original_semantics
    ):
        outcome = Outcome.EXACT
    elif left == right:
        outcome = Outcome.NORMALIZED
    elif rounded is not None and rounded[0] == rounded[1]:
        outcome = Outcome.ROUNDED
    elif tolerance:
        outcome = Outcome.TOLERANCE
    else:
        outcome = Outcome.VALUE_MISMATCH
    explanation = _VALUE_EXPLANATIONS[outcome]
    return RuleResult(
        source,
        target,
        rules,
        outcome,
        explanation,
        difference,
        relative,
        rounded,
        unit,
        checks=tuple(checks),
    )


_VALUE_EXPLANATIONS = {
    Outcome.EXACT: "Original values are semantically equal.",
    Outcome.NORMALIZED: "Normalized values are semantically equal.",
    Outcome.ROUNDED: "Rounded normalized values are equal.",
    Outcome.TOLERANCE: "The unrounded difference satisfies the configured tolerance.",
    Outcome.VALUE_MISMATCH: "No applicable equality rule accepted the values.",
}
