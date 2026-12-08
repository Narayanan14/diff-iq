"""Session-owned comparison settings and version-bound preliminary assessment."""

from dataclasses import replace

from diffiq.domain.comparison import (
    CheckStatus,
    ComparisonAssessment,
    ComparisonCheck,
    ComparisonMode,
    ComparisonSettings,
    ModeValidationEvidence,
    ValidationBasis,
    assess_comparison,
)
from diffiq.domain.schema import NameMatching, SchemaPolicy
from diffiq.domain.sources import Side
from diffiq.services.dataset_ingestion import DatasetIngestion
from diffiq.services.dataset_selection import DatasetSelection
from diffiq.services.schema_comparison import SchemaComparison, SchemaLimits


class ComparisonSetup:
    def __init__(
        self,
        owner: str,
        selection: DatasetSelection,
        ingestion: DatasetIngestion,
        *,
        schema_limits: SchemaLimits = SchemaLimits(),
    ) -> None:
        self._owner = owner
        self._selection = selection
        self._ingestion = ingestion
        self._settings = ComparisonSettings()
        self.schema = SchemaComparison(
            selection, ingestion, lambda: self._settings.schema, schema_limits
        )

    @property
    def settings(self) -> ComparisonSettings:
        with self._selection.locked():
            return self._settings

    def set_mode(self, mode: ComparisonMode | str) -> ComparisonSettings:
        selected = ComparisonMode(mode)
        with self._selection.locked():
            if selected is not self._settings.mode:
                self._settings = replace(
                    self._settings, mode=selected, revision=self._settings.revision + 1
                )
            return self._settings

    def set_schema(
        self, *, policy: SchemaPolicy | None = None, name_matching: NameMatching | None = None
    ) -> ComparisonSettings:
        with self._selection.locked():
            schema = self._settings.schema
            updated = replace(
                schema,
                policy=SchemaPolicy(policy) if policy is not None else schema.policy,
                name_matching=NameMatching(name_matching)
                if name_matching is not None
                else schema.name_matching,
            )
            if updated != schema:
                self._settings = replace(
                    self._settings,
                    revision=self._settings.revision + 1,
                    schema=replace(updated, revision=schema.revision + 1),
                )
            return self._settings

    def assess(self, evidence: ModeValidationEvidence | None = None) -> ComparisonAssessment:
        with self._selection.locked():
            source = self._ingestion.get(Side.SOURCE)
            target = self._ingestion.get(Side.TARGET)
            basis = ValidationBasis(
                self._owner,
                self._settings,
                source.dataset.identity.version if source.dataset is not None else None,
                target.dataset.identity.version if target.dataset is not None else None,
            )
            ready = source.ready and target.ready
            schema = self.schema.current()
            check = None
            if schema.diagnostic is not None:
                check = ComparisonCheck(CheckStatus.BLOCKED, schema.diagnostic.message)
            if schema.report is not None:
                if (
                    schema.report.has_structural_differences
                    and basis.settings.schema.policy is SchemaPolicy.STRICT
                ):
                    check = ComparisonCheck(
                        CheckStatus.BLOCKED,
                        "Strict schema policy requires resolution of unmatched or ambiguous columns.",
                    )
                else:
                    check = ComparisonCheck(
                        CheckStatus.PASSED,
                        "Initial structural check passed under the selected schema policy.",
                    )
        return assess_comparison(basis, inputs_ready=ready, evidence=evidence, schema_check=check)
