"""Independent exact R10 scalar oracles and matching-stage restrictions."""

from decimal import Decimal
from fractions import Fraction
from uuid import uuid4

import pytest

from diffiq.domain.comparison_evaluation import (
    Outcome,
    evaluate,
    identical_first,
    keyless_signature,
    reconciliation_key,
    rounded_number,
)
from diffiq.domain.comparison_operands import ComparisonOperand, Domain, SemanticValue
from diffiq.domain.comparison_rules import (
    Combination,
    ComparisonRules,
    Rounding,
    RoundingMode,
    TemporalTolerance,
    TemporalUnit,
)
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.normalization_prepare import CellState

COLUMN = ColumnBinding(uuid4(), "amount", "Amount", 1)


def operand(value, domain=Domain.NUMBER, *, state=CellState.ORIGINAL, original=None):
    normalized = (
        None
        if value is None
        else SemanticValue(
            domain, Fraction(value) if domain not in (Domain.TEXT, Domain.BOOLEAN) else value
        )
    )
    identity = normalized if original is None else SemanticValue(Domain.TEXT, original)
    return ComparisonOperand(COLUMN, 1, None, identity, normalized, state)


@pytest.mark.parametrize(
    "value,even,away",
    [
        ("1.245", "1.24", "1.25"),
        ("-1.245", "-1.24", "-1.25"),
        ("1.255", "1.26", "1.26"),
        ("-1.255", "-1.26", "-1.26"),
    ],
)
def test_midpoints(value, even, away):
    assert rounded_number(Fraction(value), Rounding(scale=2)) == Decimal(even)
    assert rounded_number(
        Fraction(value), Rounding(scale=2, convention=RoundingMode.HALF_AWAY)
    ) == Decimal(away)


def test_precision_and_derived_width():
    tiny = Fraction(1, 10**38)
    assert rounded_number(tiny, Rounding(scale=38)) == Decimal("1e-38")
    peak = Fraction(10**38 - 1)
    formed = Fraction("9" * 37 + ".5")
    assert rounded_number(formed, Rounding(scale=0)) == Decimal("1e37")
    # Derived values deliberately permit a domain wider than configured input scales.
    assert rounded_number(peak + Fraction(1, 2), Rounding(scale=0)) == Decimal("1e38")
    result = evaluate(operand(-peak), operand(tiny), ComparisonRules())
    assert result.difference == peak + tiny and len(str(result.difference.numerator)) == 76


@pytest.mark.parametrize(
    "a,b,c,expected,diff",
    [
        ("100.004", "100.013", "0.009", Outcome.TOLERANCE, "0.009"),
        ("100.004", "100.013", "0.005", Outcome.VALUE_MISMATCH, "0.009"),
        ("100.001", "100.002", "0.01", Outcome.ROUNDED, "0.001"),
        ("100", "100.50", "0.50", Outcome.TOLERANCE, "0.50"),
        ("100", "100.5001", "0.50", Outcome.VALUE_MISMATCH, "0.5001"),
    ],
)
def test_h04_and_inclusive_absolute(a, b, c, expected, diff):
    result = evaluate(
        operand(a), operand(b), ComparisonRules(absolute=c, rounding=Rounding(scale=2))
    )
    assert result.outcome is expected and result.difference == Fraction(diff)


@pytest.mark.parametrize(
    "a,b,p,expected,ratio",
    [
        ("100", "105", "5", Outcome.TOLERANCE, 5),
        ("-100", "-105", "5", Outcome.TOLERANCE, 5),
        ("-100", "-105.0001", "5", Outcome.VALUE_MISMATCH, "5.0001"),
        ("80", "100", "22", Outcome.VALUE_MISMATCH, 25),
        ("100", "80", "22", Outcome.TOLERANCE, 20),
        ("0", "0", "0", Outcome.EXACT, None),
        ("0", "0.01", "200", Outcome.VALUE_MISMATCH, None),
        ("0.004", "0.006", "50", Outcome.TOLERANCE, 50),
        ("1", "2.5", "150", Outcome.TOLERANCE, 150),
        ("3", "4", "33.333333333333333333", Outcome.VALUE_MISMATCH, "100/3"),
    ],
)
def test_relative_direction_zero_and_exact_ratio(a, b, p, expected, ratio):
    result = evaluate(
        operand(a), operand(b), ComparisonRules(relative=p, rounding=Rounding(scale=2))
    )
    assert result.outcome is expected
    assert result.relative_percent == (None if ratio is None else Fraction(ratio))


@pytest.mark.parametrize(
    "source,target,ab,rel,any_match,all_match",
    [
        ("100", "102", "2", "1", True, False),
        ("100", "102", "1", "2", True, False),
        ("100", "102", "2", "2", True, True),
        ("100", "102", "1", "1", False, False),
        ("100.004", "100.013", "0.009", "0.009", True, True),
    ],
)
def test_any_and_all_use_independent_unrounded_conditions(
    source, target, ab, rel, any_match, all_match
):
    pair = operand(source), operand(target)
    for combination, allowed in ((Combination.ANY, any_match), (Combination.ALL, all_match)):
        result = evaluate(
            *pair,
            ComparisonRules(
                rounding=Rounding(scale=2), absolute=ab, relative=rel, combination=combination
            ),
        )
        assert (result.outcome is Outcome.TOLERANCE) is allowed


def test_error_null_and_matching_paths_are_separate():
    genuine = operand(None, state=CellState.ORIGINAL_NULL)
    derived = operand(None, state=CellState.NORMALIZED_NULL, original="N/A")
    error = operand(None, state=CellState.EXCEL_ERROR)
    failed = operand(None, state=CellState.FAILED)
    exact = ComparisonRules()
    assert evaluate(genuine, genuine, exact).outcome is Outcome.NULL
    assert evaluate(genuine, derived, exact).normalized_null
    assert evaluate(genuine, operand(0), exact).outcome is Outcome.NULL_MISMATCH
    assert (
        evaluate(genuine, genuine, ComparisonRules(nulls_equal=False)).outcome
        is Outcome.NULL_MISMATCH
    )
    for source, target in (
        (error, error),
        (error, operand("#N/A", Domain.TEXT)),
        (failed, genuine),
    ):
        assert evaluate(source, target, exact).outcome is Outcome.ERROR
    assert reconciliation_key(genuine) is None and reconciliation_key(failed) is None
    assert identical_first(derived, nulls_equal=False) is None
    assert identical_first(derived, nulls_equal=True) == identical_first(genuine, nulls_equal=True)
    assert keyless_signature(derived, exact) == keyless_signature(genuine, exact)
    assert keyless_signature(failed, exact) is None
    with pytest.raises(ValueError, match="Keyless"):
        keyless_signature(genuine, ComparisonRules(relative="1"))
    with pytest.raises(ValueError, match="Keyless"):
        keyless_signature(genuine, ComparisonRules(nulls_equal=False))
    a, b = operand("1.244"), operand("1.243")
    rounding = ComparisonRules(rounding=Rounding(scale=2))
    assert reconciliation_key(a) != reconciliation_key(b)
    assert identical_first(a, nulls_equal=True) != identical_first(b, nulls_equal=True)
    assert keyless_signature(a, rounding) == keyless_signature(b, rounding)


@pytest.mark.parametrize(
    "unit,micros",
    [
        (TemporalUnit.MILLISECONDS, 1000),
        (TemporalUnit.SECONDS, 1_000_000),
        (TemporalUnit.MINUTES, 60_000_000),
        (TemporalUnit.HOURS, 3_600_000_000),
        (TemporalUnit.DAYS, 86_400_000_000),
    ],
)
def test_timestamp_inclusive_boundaries(unit, micros):
    rules = ComparisonRules(temporal=TemporalTolerance(amount="1", unit=unit))
    assert (
        evaluate(operand(0, Domain.INSTANT), operand(micros, Domain.INSTANT), rules).outcome
        is Outcome.TOLERANCE
    )
    assert (
        evaluate(operand(0, Domain.LOCAL), operand(micros + 1, Domain.LOCAL), rules).outcome
        is Outcome.VALUE_MISMATCH
    )


def test_date_requires_whole_days_and_mixed_domains_require_conversion():
    rules = ComparisonRules(temporal=TemporalTolerance(amount="1", unit=TemporalUnit.DAYS))
    assert (
        evaluate(operand(1, Domain.DATE), operand(2, Domain.DATE), rules).outcome
        is Outcome.TOLERANCE
    )
    with pytest.raises(ValueError, match="R09"):
        evaluate(operand(1, Domain.DATE), operand(2, Domain.LOCAL), rules)
    with pytest.raises(ValueError, match="whole calendar days"):
        evaluate(
            operand(1, Domain.DATE),
            operand(2, Domain.DATE),
            ComparisonRules(temporal=TemporalTolerance(amount="0.5", unit=TemporalUnit.DAYS)),
        )
