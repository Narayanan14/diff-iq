"""Session setup operation for evaluating a user-prescribed pair of original cells."""

from dataclasses import dataclass
from decimal import InvalidOperation

from diffiq.domain.comparison_evaluation import RuleResult, evaluate
from diffiq.domain.comparison_operands import operand_at
from diffiq.domain.comparison_rules import ComparisonRules
from diffiq.domain.mapping import ColumnPair
from diffiq.domain.normalization_prepare import NormalizationLimits, prepare_columns
from diffiq.domain.profiling import ProfileLimitError
from diffiq.services.normalization_analysis import PreparationScope, excel_epoch


@dataclass(frozen=True, slots=True)
class ProbePlan:
    pair: ColumnPair
    source: PreparationScope
    target: PreparationScope
    rules: ComparisonRules
    rows: tuple[int, int]


@dataclass(frozen=True, slots=True)
class ComparisonProbe:
    plan: ProbePlan
    result: RuleResult

    def locators(self) -> tuple[dict[str, int], dict[str, int]]:
        return (
            self.plan.source.dataset.lineage.row(self.plan.rows[0], named=True),
            self.plan.target.dataset.lineage.row(self.plan.rows[1], named=True),
        )


def evaluate_probe(plan: ProbePlan, limits: NormalizationLimits) -> ComparisonProbe:
    side_limits = NormalizationLimits(
        work_bytes=max(1, limits.work_bytes // 2),
        component_cells=max(1, limits.component_cells // 2),
    )
    left_epoch, right_epoch = excel_epoch(plan.source.dataset), excel_epoch(plan.target.dataset)
    left = prepare_columns(
        plan.source.dataset, plan.source.rules, epoch=left_epoch, limits=side_limits
    )
    right = prepare_columns(
        plan.target.dataset, plan.target.rules, epoch=right_epoch, limits=side_limits
    )
    try:
        return ComparisonProbe(
            plan,
            evaluate(
                operand_at(left, plan.pair.source, plan.rows[0], epoch=left_epoch),
                operand_at(right, plan.pair.target, plan.rows[1], epoch=right_epoch),
                plan.rules,
            ),
        )
    except (ProfileLimitError, InvalidOperation):
        raise ValueError("Native operand exceeds the exact comparison work limit.") from None
