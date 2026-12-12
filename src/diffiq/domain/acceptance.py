"""Evaluate Decision 64 and Strict criteria from canonical result evidence."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from fractions import Fraction

from diffiq.domain.acceptance_config import AcceptanceConfig, AcceptanceMode
from diffiq.domain.result_metrics import Metric, MetricState, RecordMetrics
from diffiq.domain.result_quality import SchemaResolution, SideQuality


class Verdict(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_EVALUATED = "NOT_EVALUATED"


class CriterionOutcome(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class Criterion(StrEnum):
    OVERALL = "Overall match percentage"
    MISMATCH_PAIRS = "Mismatched pairs"
    SOURCE_ONLY = "Source-only count"
    TARGET_ONLY = "Target-only count"
    QUALITY_GUARD = "Allow data-quality exclusions"
    ACTIVE_ERRORS = "Originals with reconciliation-affecting errors"
    INVALID_KEYS = "Invalid reconciliation keys"
    DUPLICATE_EXCLUSIONS = "Excluded reconciliation duplicates"
    UNRESOLVED_DUPLICATES = "Unresolved reconciliation duplicates"
    UNRESOLVED_DEDUPLICATION = "Unresolved requested deduplication"
    DEDUPLICATION_INPUT_ISSUES = "Originals with deduplication input issues"
    SCHEMA_ISSUES = "Unresolved applicable schema findings"


@dataclass(frozen=True, slots=True)
class CriterionResult:
    criterion: Criterion
    expected: Decimal | int | bool | None
    actual: Metric
    outcome: CriterionOutcome
    reason: str


@dataclass(frozen=True, slots=True)
class AcceptanceEvaluation:
    settings: AcceptanceConfig
    verdict: Verdict
    reason: str
    criteria: tuple[CriterionResult, ...] = ()


def _meets_percentage(actual: Fraction | int, expected: Decimal) -> bool:
    if not actual:
        return expected == 0
    # Avoid constructing a huge power of ten for a tiny positive decimal threshold.
    if expected.is_zero() or expected.adjusted() < -len(str(Fraction(actual).denominator)):
        return True
    return actual >= Fraction(expected)


def _numeric(
    criterion: Criterion, expected: Decimal | int | None, actual: Metric, *, minimum: bool = False
) -> CriterionResult:
    if expected is None:
        return CriterionResult(
            criterion, expected, actual, CriterionOutcome.NOT_CONFIGURED, "No threshold configured."
        )
    if actual.state is MetricState.NOT_APPLICABLE:
        return CriterionResult(
            criterion,
            expected,
            actual,
            CriterionOutcome.NOT_APPLICABLE,
            actual.reason or "Unavailable in this mode.",
        )
    if actual.value is None:
        return CriterionResult(
            criterion,
            expected,
            actual,
            CriterionOutcome.FAIL,
            f"{actual.reason} Review the comparison population.",
        )
    if minimum:
        assert isinstance(expected, Decimal)
        meets = _meets_percentage(actual.value, expected)
    else:
        assert isinstance(expected, int)
        meets = actual.value <= expected
    return CriterionResult(
        criterion,
        expected,
        actual,
        CriterionOutcome.PASS if meets else CriterionOutcome.FAIL,
        "Meets criterion." if meets else "Observed value is outside the configured limit.",
    )


def _strict(
    settings: AcceptanceConfig,
    metrics: RecordMetrics,
    source: SideQuality,
    target: SideQuality,
    schema: SchemaResolution,
) -> AcceptanceEvaluation:
    quality_sides = (source, target)
    keyed = source.prepared_duplicates is not None
    no_key = Metric.inapplicable("Reconciliation keys apply only in key-based mode.")

    def keyed_count(value: int) -> Metric:
        return Metric.count(value) if keyed else no_key

    overall = _numeric(Criterion.OVERALL, Decimal(100), metrics.overall_rate, minimum=True)
    criteria = (
        overall,
        _numeric(Criterion.MISMATCH_PAIRS, 0, metrics.ordinary_mismatches),
        _numeric(Criterion.SOURCE_ONLY, 0, Metric.count(metrics.counts.source_only)),
        _numeric(Criterion.TARGET_ONLY, 0, Metric.count(metrics.counts.target_only)),
        _numeric(
            Criterion.ACTIVE_ERRORS,
            0,
            Metric.count(sum(item.active_error_records for item in quality_sides)),
        ),
        _numeric(
            Criterion.INVALID_KEYS, 0, keyed_count(sum(item.invalid_keys for item in quality_sides))
        ),
        _numeric(
            Criterion.DUPLICATE_EXCLUSIONS,
            0,
            keyed_count(sum(item.duplicate_exclusions for item in quality_sides)),
        ),
        _numeric(
            Criterion.UNRESOLVED_DUPLICATES,
            0,
            keyed_count(sum(item.unresolved_duplicate_records for item in quality_sides)),
        ),
        _numeric(
            Criterion.UNRESOLVED_DEDUPLICATION,
            0,
            Metric.count(sum(item.unresolved_deduplication_groups for item in quality_sides)),
        ),
        _numeric(
            Criterion.DEDUPLICATION_INPUT_ISSUES,
            0,
            Metric.count(sum(item.deduplication_input_issue_records for item in quality_sides)),
        ),
        _numeric(Criterion.SCHEMA_ISSUES, 0, Metric.count(schema.unresolved_count)),
    )
    if any(item.outcome is CriterionOutcome.FAIL for item in criteria):
        return AcceptanceEvaluation(
            settings, Verdict.FAIL, "One or more Strict criteria failed.", criteria
        )
    return AcceptanceEvaluation(
        settings, Verdict.PASS, "All applicable Strict criteria passed.", criteria
    )


def evaluate_acceptance(
    settings: AcceptanceConfig,
    metrics: RecordMetrics,
    source: SideQuality,
    target: SideQuality,
    schema: SchemaResolution,
) -> AcceptanceEvaluation:
    if settings.mode is AcceptanceMode.INFORMATIONAL:
        return AcceptanceEvaluation(
            settings,
            Verdict.NOT_EVALUATED,
            "Informational mode displays outcomes without evaluation.",
        )
    if settings.mode is AcceptanceMode.STRICT:
        return _strict(settings, metrics, source, target, schema)

    numeric = (
        _numeric(Criterion.OVERALL, settings.minimum_overall, metrics.overall_rate, minimum=True),
        _numeric(
            Criterion.MISMATCH_PAIRS, settings.maximum_mismatches, metrics.ordinary_mismatches
        ),
        _numeric(
            Criterion.SOURCE_ONLY,
            settings.maximum_source_only,
            Metric.count(metrics.counts.source_only),
        ),
        _numeric(
            Criterion.TARGET_ONLY,
            settings.maximum_target_only,
            Metric.count(metrics.counts.target_only),
        ),
    )
    excluded = metrics.counts.source.quality_excluded + metrics.counts.target.quality_excluded
    guard_satisfied = settings.allow_quality_exclusions or excluded == 0
    guard = CriterionResult(
        Criterion.QUALITY_GUARD,
        settings.allow_quality_exclusions,
        Metric.count(excluded),
        CriterionOutcome.PASS if guard_satisfied else CriterionOutcome.FAIL,
        "Quality exclusion permission is satisfied."
        if guard_satisfied
        else "Quality exclusions occurred. Review them or explicitly allow exclusions.",
    )
    criteria = (*numeric, guard)
    failures = tuple(item for item in numeric if item.outcome is CriterionOutcome.FAIL)
    if not guard_satisfied:
        return AcceptanceEvaluation(settings, Verdict.FAIL, guard.reason, criteria)
    if any(item.actual.state is MetricState.UNDEFINED for item in failures):
        return AcceptanceEvaluation(
            settings, Verdict.FAIL, "An applicable configured metric is undefined.", criteria
        )
    if failures:
        return AcceptanceEvaluation(
            settings, Verdict.FAIL, "One or more configured thresholds failed.", criteria
        )
    if not any(item.outcome is CriterionOutcome.PASS for item in numeric):
        return AcceptanceEvaluation(
            settings,
            Verdict.NOT_EVALUATED,
            "No applicable numeric thresholds are configured.",
            criteria,
        )
    return AcceptanceEvaluation(
        settings, Verdict.PASS, "All applicable configured criteria passed.", criteria
    )
