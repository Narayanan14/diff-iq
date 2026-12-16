"""Labels and display values shared by visual report adapters."""

from fractions import Fraction

from diffiq.domain.result_metrics import Metric, RecordMetrics
from diffiq.services.export_settings import ReportSection

SECTION_TITLES = {
    ReportSection.SUMMARY: "Reconciliation Overview",
    ReportSection.DATASETS: "Dataset Summary",
    ReportSection.SCHEMA: "Schema Analysis",
    ReportSection.COLUMNS: "Column Statistics",
    ReportSection.ACCEPTANCE: "Acceptance Evaluation",
    ReportSection.QUALITY: "Data Quality Summary",
    ReportSection.EXECUTION: "Execution Details",
    ReportSection.CONFIGURATION: "Applied Configuration",
}


def metric_label(metric: Metric) -> str:
    if metric.value is None:
        return f"N/A ({metric.state})"
    if isinstance(metric.value, Fraction):
        percent = f"{float(metric.value):.6g}%"
        if metric.value.denominator != 1:
            return f"{percent} (exact: {metric.value}%)"
        return percent
    return str(metric.value)


def outcome_counts(metrics: RecordMetrics) -> tuple[tuple[str, int], ...]:
    counts = metrics.counts
    distribution = (
        ("Exact matches", counts.exact_matches),
        ("Rule-based matches", counts.rule_matches),
        ("Mismatched pairs", metrics.ordinary_mismatches.value),
        ("Conversion-error pairs", metrics.retained_error_pairs.value),
        ("Source only", counts.source_only),
        ("Target only", counts.target_only),
    )
    return tuple((label, count) for label, count in distribution if isinstance(count, int))
