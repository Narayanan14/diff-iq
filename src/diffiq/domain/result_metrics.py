"""Canonical rates and column distributions for a completed reconciliation."""

from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from typing import TYPE_CHECKING

import polars as pl

from diffiq.domain.comparison_evaluation import Outcome
from diffiq.domain.mapping import ColumnPair
from diffiq.domain.paired_matching import CELL_OUTCOMES, PairedEvidence

if TYPE_CHECKING:
    from diffiq.domain.reconciliation import ReconciliationCounts


class MetricState(StrEnum):
    DEFINED = "DEFINED"
    UNDEFINED = "UNDEFINED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True, slots=True)
class Metric:
    state: MetricState
    value: int | Fraction | None
    reason: str | None = None
    numerator: int | None = None
    denominator: int | None = None

    @classmethod
    def count(cls, value: int) -> "Metric":
        return cls(MetricState.DEFINED, value)

    @classmethod
    def inapplicable(cls, reason: str) -> "Metric":
        return cls(MetricState.NOT_APPLICABLE, None, reason)

    @classmethod
    def percent(cls, numerator: int, denominator: int, population: str) -> "Metric":
        if denominator == 0:
            return cls(MetricState.UNDEFINED, None, f"No {population}.", numerator, denominator)
        return cls(
            MetricState.DEFINED,
            Fraction(100 * numerator, denominator),
            None,
            numerator,
            denominator,
        )


@dataclass(frozen=True, slots=True)
class RecordMetrics:
    counts: "ReconciliationCounts"
    total_matches: int
    overall_units: int
    compared_pairs: Metric
    ordinary_mismatches: Metric
    retained_error_pairs: Metric
    overall_rate: Metric
    paired_rate: Metric
    source_eligible_coverage: Metric
    target_eligible_coverage: Metric
    source_original_coverage: Metric
    target_original_coverage: Metric

    @property
    def overall_unmatched_rate(self) -> Metric:
        return Metric.percent(
            self.counts.source_only + self.counts.target_only,
            self.overall_units,
            "overall comparison units",
        )


def record_metrics(counts: "ReconciliationCounts") -> RecordMetrics:
    matched = counts.exact_matches + counts.rule_matches
    keyless = Metric.inapplicable("Keyless reconciliation compares occurrences without pairs.")
    pairs = counts.compared_pairs
    units = (matched if pairs is None else pairs) + counts.source_only + counts.target_only
    return RecordMetrics(
        counts,
        matched,
        units,
        keyless if pairs is None else Metric.count(pairs),
        keyless if counts.mismatch_pairs is None else Metric.count(counts.mismatch_pairs),
        keyless
        if counts.conversion_error_pairs is None
        else Metric.count(counts.conversion_error_pairs),
        Metric.percent(matched, units, "overall comparison units"),
        keyless if pairs is None else Metric.percent(matched, pairs, "compared pairs"),
        Metric.percent(matched, counts.source.eligible, "eligible source records"),
        Metric.percent(matched, counts.target.eligible, "eligible target records"),
        Metric.percent(matched, counts.source.original, "original source records"),
        Metric.percent(matched, counts.target.original, "original target records"),
    )


@dataclass(frozen=True, slots=True)
class ColumnMetrics:
    mapping: ColumnPair
    evaluated: int
    outcomes: tuple[tuple[Outcome, int], ...]
    matches: int
    mismatches: int
    errors: int

    match_rate: Metric
    mismatch_rate: Metric
    error_rate: Metric
    outcome_rates: tuple[tuple[Outcome, Metric], ...]


def column_metrics(
    paired: PairedEvidence, mappings: tuple[ColumnPair, ...]
) -> tuple[ColumnMetrics, ...]:
    codes = paired.cell_codes
    result = []
    for index, mapping in enumerate(mappings):
        frequencies = dict(codes[f"column_{index}"].value_counts().iter_rows())
        outcomes = tuple(
            (outcome, frequencies.get(code, 0)) for code, outcome in enumerate(CELL_OUTCOMES)
        )
        counts = dict(outcomes)
        mismatches = counts[Outcome.VALUE_MISMATCH] + counts[Outcome.NULL_MISMATCH]
        errors = counts[Outcome.ERROR]
        if sum(counts.values()) != codes.height:
            raise ValueError("Column classifications do not conserve evaluated pairs.")
        matches = codes.height - mismatches - errors
        population = "evaluated pairs for this column"
        result.append(
            ColumnMetrics(
                mapping,
                codes.height,
                outcomes,
                matches,
                mismatches,
                errors,
                Metric.percent(matches, codes.height, population),
                Metric.percent(mismatches, codes.height, population),
                Metric.percent(errors, codes.height, population),
                tuple(
                    (outcome, Metric.percent(count, codes.height, population))
                    for outcome, count in outcomes
                ),
            )
        )
    # Every included mapping has the same evaluated population. Keep mapping order for ties.
    return tuple(sorted(result, key=lambda item: -item.mismatches))


@dataclass(frozen=True, slots=True)
class DuplicateCounts:
    groups: int
    members: int
    excess: int


def duplicate_counts(group_sizes: pl.Series) -> DuplicateCounts:
    repeated = group_sizes.filter(group_sizes > 1)
    members = int(repeated.sum())
    return DuplicateCounts(len(repeated), members, members - len(repeated))
