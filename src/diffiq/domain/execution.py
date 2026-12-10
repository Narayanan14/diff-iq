"""Immutable inputs and diagnostics for an admitted reconciliation attempt."""

from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID

from diffiq.domain.comparison import ComparisonAssessment
from diffiq.domain.comparison_rules import ComparisonRules
from diffiq.domain.dataset import Dataset
from diffiq.domain.mapping import ColumnPair, MappingReport
from diffiq.domain.normalization import EffectiveRule
from diffiq.domain.normalization_prepare import NormalizationLimits
from diffiq.domain.schema import SchemaReport
from diffiq.domain.sources import Side


class ExecutionStage(StrEnum):
    ADMISSION = "admission"
    PREPARATION = "preparation"
    CONVERSION = "conversion"
    DEDUPLICATION = "deduplication"
    MATCHING_INPUTS = "matching_inputs"
    MATCHING = "matching"
    PUBLICATION = "publication"


class ExecutionFailure(StrEnum):
    VALIDATION_FAILED = "VALIDATION_FAILED"
    FAILED = "FAILED"


class Severity(StrEnum):
    BLOCKING = "blocking"
    WARNING = "warning"
    INFORMATION = "information"


@dataclass(frozen=True, slots=True)
class ExecutionDiagnostic:
    stage: ExecutionStage
    severity: Severity
    code: str
    message: str
    side: Side | None = None
    column_id: str | None = None


@dataclass(frozen=True, slots=True)
class ExecutionInput:
    original: Dataset[object] = field(repr=False)
    epoch: str
    normalization: tuple[EffectiveRule, ...]


@dataclass(frozen=True, slots=True)
class CompatibilityConversion:
    pair: ColumnPair
    source_conversion: bool
    target_conversion: bool


@dataclass(frozen=True, slots=True)
class ExecutionPlan:
    attempt_id: UUID
    assessment: ComparisonAssessment
    source: ExecutionInput
    target: ExecutionInput
    schema: SchemaReport
    mapping: MappingReport
    keys: tuple[ColumnPair, ...]
    rules: tuple[tuple[ColumnPair, ComparisonRules], ...]
    required_conversions: tuple[CompatibilityConversion, ...]
    limits: NormalizationLimits
    diagnostics: tuple[ExecutionDiagnostic, ...]

    estimated_work_bytes: int

    @property
    def session(self) -> str:
        return self.assessment.basis.session


@dataclass(frozen=True, slots=True)
class ExecutionAdmission:
    plan: ExecutionPlan | None
    diagnostics: tuple[ExecutionDiagnostic, ...]
    failure: ExecutionFailure | None = None
