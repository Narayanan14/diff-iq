"""Session-owned comparison settings and version-bound preliminary assessment."""

from diffiq.domain.comparison import (
    ComparisonAssessment,
    ComparisonMode,
    ComparisonSettings,
    ModeValidationEvidence,
    ValidationBasis,
    assess_comparison,
)
from diffiq.domain.sources import Side
from diffiq.services.dataset_ingestion import DatasetIngestion
from diffiq.services.dataset_selection import DatasetSelection


class ComparisonSetup:
    def __init__(
        self, owner: str, selection: DatasetSelection, ingestion: DatasetIngestion
    ) -> None:
        self._owner = owner
        self._selection = selection
        self._ingestion = ingestion
        self._settings = ComparisonSettings()

    @property
    def settings(self) -> ComparisonSettings:
        with self._selection.locked():
            return self._settings

    def set_mode(self, mode: ComparisonMode | str) -> ComparisonSettings:
        selected = ComparisonMode(mode)
        with self._selection.locked():
            if selected is not self._settings.mode:
                self._settings = ComparisonSettings(selected, self._settings.revision + 1)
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
        return assess_comparison(basis, inputs_ready=ready, evidence=evidence)
