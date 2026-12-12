"""Comparison mode vocabulary and preliminary compatibility policy."""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from diffiq.domain.acceptance_config import AcceptanceConfig
from diffiq.domain.comparison_rules import RuleSettings
from diffiq.domain.duplicates import DuplicateSettings
from diffiq.domain.keys import KeySettings
from diffiq.domain.mapping import MappingSettings
from diffiq.domain.normalization import NormalizationSettings
from diffiq.domain.schema import SchemaSettings


class ComparisonMode(StrEnum):
    KEY_BASED = "key_based"
    ROW_POSITION = "row_position"
    KEYLESS = "keyless"


@dataclass(frozen=True, slots=True)
class ComparisonSettings:
    mode: ComparisonMode = ComparisonMode.KEY_BASED
    revision: int = 0
    schema: SchemaSettings = SchemaSettings()
    mapping: MappingSettings = MappingSettings()
    key: KeySettings = KeySettings()
    duplicates: DuplicateSettings = DuplicateSettings()
    normalization: NormalizationSettings = NormalizationSettings()
    rules: RuleSettings = RuleSettings()
    acceptance: AcceptanceConfig = AcceptanceConfig()


@dataclass(frozen=True, slots=True)
class ValidationBasis:
    """Internal scope for evidence produced against current settings and originals."""

    session: str
    settings: ComparisonSettings
    source_version: UUID | None
    target_version: UUID | None


@dataclass(frozen=True, slots=True)
class ModeValidationEvidence:
    """Facts supplied by the owners of mapping, key and rule validation."""

    basis: ValidationBasis
    mappings_valid: bool | None = None
    keys_valid: bool | None = None
    rules_valid: bool | None = None
    numeric_tolerance_enabled: bool | None = None
    temporal_tolerance_enabled: bool | None = None
    nulls_equal: bool | None = None


class CheckStatus(StrEnum):
    PASSED = "Passed"
    PENDING = "Pending"
    BLOCKED = "Blocked"


@dataclass(frozen=True, slots=True)
class ComparisonCheck:
    status: CheckStatus
    message: str


@dataclass(frozen=True, slots=True)
class ComparisonAssessment:
    basis: ValidationBasis
    checks: tuple[ComparisonCheck, ...]

    @property
    def status(self) -> CheckStatus:
        if any(check.status is CheckStatus.BLOCKED for check in self.checks):
            return CheckStatus.BLOCKED
        if any(check.status is CheckStatus.PENDING for check in self.checks):
            return CheckStatus.PENDING
        return CheckStatus.PASSED


def _check(value: bool | None, subject: str, correction: str) -> ComparisonCheck:
    if value is None:
        return ComparisonCheck(CheckStatus.PENDING, f"{subject} validation is unavailable.")
    if not value:
        return ComparisonCheck(CheckStatus.BLOCKED, correction)
    return ComparisonCheck(CheckStatus.PASSED, f"{subject} validated.")


def assess_comparison(
    basis: ValidationBasis,
    *,
    inputs_ready: bool,
    evidence: ModeValidationEvidence | None = None,
    schema_check: ComparisonCheck | None = None,
) -> ComparisonAssessment:
    if evidence is None or evidence.basis != basis:
        evidence = ModeValidationEvidence(basis)
    checks = [
        _check(
            inputs_ready,
            "Input datasets",
            "Ingest both datasets and apply or discard outstanding parsing changes.",
        ),
        schema_check or ComparisonCheck(CheckStatus.PENDING, "Schema comparison is unavailable."),
        _check(
            evidence.mappings_valid,
            "Comparison mappings",
            "Provide valid mapped comparison columns.",
        ),
    ]
    if basis.settings.mode is ComparisonMode.KEY_BASED:
        checks.append(
            _check(evidence.keys_valid, "Reconciliation keys", "Provide valid reconciliation keys.")
        )
    checks.append(
        _check(
            evidence.rules_valid, "Comparison rules", "Correct the incompatible comparison rules."
        )
    )
    if basis.settings.mode is ComparisonMode.KEYLESS:
        for enabled, kind in (
            (evidence.numeric_tolerance_enabled, "numeric"),
            (evidence.temporal_tolerance_enabled, "temporal"),
        ):
            allowed = None if enabled is None else not enabled
            checks.append(
                _check(
                    allowed,
                    f"Keyless {kind} tolerance policy",
                    f"Disable {kind} tolerance for keyless comparison.",
                )
            )
        checks.append(
            _check(
                evidence.nulls_equal,
                "Keyless null equality",
                "Enable null-to-null equality for keyless comparison.",
            )
        )
    return ComparisonAssessment(basis, tuple(checks))
