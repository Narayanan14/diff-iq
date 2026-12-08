"""Session-owned preview and detailed-profile operations."""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

import polars as pl
from pydantic import BaseModel, ConfigDict, Field, PositiveInt

from diffiq.domain.dataset import Diagnostic
from diffiq.domain.profiling import DatasetProfile, ProfileLimitError, profile_dataset
from diffiq.domain.sources import Side
from diffiq.services.dataset_ingestion import DatasetIngestion, ParsedDataset
from diffiq.services.dataset_selection import DatasetSelection
from diffiq.services.ingestion_contracts import EffectiveExcelSettings

DEFAULT_PREVIEW_ROWS = 100


class ProfilingLimits(BaseModel):
    model_config = ConfigDict(frozen=True)

    preview_rows: int = Field(default=500, ge=DEFAULT_PREVIEW_ROWS)
    preview_bytes: PositiveInt = 2 * 1024 * 1024
    work_bytes: PositiveInt = 256 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class DatasetPreview:
    dataset: ParsedDataset
    values: pl.DataFrame
    lineage: pl.DataFrame
    limited: bool


@dataclass(frozen=True, slots=True)
class ProfileState:
    profile: DatasetProfile | None = None
    diagnostic: Diagnostic | None = None
    busy: bool = False


class ProfileUnavailable(ValueError):
    """No current dataset or the session already has an active profile operation."""


def _compute(dataset: ParsedDataset, limits: ProfilingLimits) -> DatasetProfile:
    settings = dataset.effective_settings
    epoch = settings.evidence.epoch if isinstance(settings, EffectiveExcelSettings) else "1900"
    return profile_dataset(dataset, epoch=epoch, work_bytes=limits.work_bytes)


class DatasetProfiling:
    def __init__(
        self,
        selection: DatasetSelection,
        ingestion: DatasetIngestion,
        limits: ProfilingLimits,
        compute: Callable[[ParsedDataset, ProfilingLimits], DatasetProfile] = _compute,
    ) -> None:
        self._selection = selection
        self._ingestion = ingestion
        self.limits = limits
        self._compute = compute
        self._state: dict[Side, ProfileState] = {}
        self._active = False
        ingestion.on_dataset_invalidation(self._invalidate)

    def _invalidate(self, side: Side) -> None:
        self._state.pop(side, None)

    def _dataset(self, side: Side, version: UUID | None) -> ParsedDataset:
        dataset = self._ingestion.get(side).dataset
        if dataset is None or (version is not None and dataset.identity.version != version):
            raise ProfileUnavailable("Ingest the current dataset first.")
        return dataset

    def preview(
        self, side: Side, rows: int = DEFAULT_PREVIEW_ROWS, *, version: UUID | None = None
    ) -> DatasetPreview:
        if not 1 <= rows <= self.limits.preview_rows:
            raise ProfileUnavailable(
                f"Choose between 1 and {self.limits.preview_rows} preview rows."
            )
        with self._selection.locked():
            dataset = self._dataset(side, version)
        values, lineage = dataset.values, dataset.lineage
        desired = min(rows, dataset.row_count)
        low, high = 0, desired
        # Find a fitting ordered prefix. Reserve space for escaping, labels and serialization.
        while low < high:
            middle = (low + high + 1) // 2
            frame = values.head(middle)
            cost = 6 * frame.estimated_size() + (frame.width + 1) * middle * 64
            if cost <= self.limits.preview_bytes:
                low = middle
            else:
                high = middle - 1
        return DatasetPreview(dataset, values.head(low), lineage.head(low), low < desired)

    def get(self, side: Side) -> ProfileState:
        with self._selection.locked():
            state = self._state.get(side, ProfileState())
            return ProfileState(state.profile, state.diagnostic, self._active)

    def run(self, side: Side, *, version: UUID | None = None) -> ProfileState:
        with self._selection.locked():
            dataset = self._dataset(side, version)
            previous = self._state.get(side)
            if previous is not None and previous.profile is not None:
                return previous
            if self._active:
                raise ProfileUnavailable("Wait for the active detailed profile to finish.")
            self._active = True

        result = ProfileState()
        try:
            profile = self._compute(dataset, self.limits)
            if profile.version != dataset.identity.version:
                raise ValueError("Profile refers to a different dataset version.")
            result = ProfileState(profile=profile)
        except ProfileLimitError:
            result = ProfileState(
                diagnostic=Diagnostic(
                    "PROFILE_LIMIT",
                    "Exact profiling exceeds the resource limit. Use a smaller dataset.",
                    side=side,
                )
            )
        except Exception:
            result = ProfileState(
                diagnostic=Diagnostic(
                    "PROFILE_FAILED",
                    "Detailed profiling could not complete. Retry or review the input.",
                    side=side,
                )
            )
        finally:
            with self._selection.locked():
                self._active = False
                if self._ingestion.get(side).dataset is dataset:
                    self._state[side] = result
                else:
                    result = ProfileState()
        return result
