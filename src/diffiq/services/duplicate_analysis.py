"""Session-owned operations for exact original duplicate evidence."""

from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

import polars as pl
from pydantic import BaseModel, ConfigDict, PositiveInt

from diffiq.domain.dataset import Diagnostic
from diffiq.domain.deduplication import (
    DeduplicationAudit,
    PreparationPending,
    prepare_deduplication,
)
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    DuplicateSettings,
    OriginalDuplicates,
    PreparationErrorPolicy,
    admit_duplicate_work,
    column_choices,
    original_duplicate_counts,
    validate_config,
)
from diffiq.domain.mapping import ColumnBinding
from diffiq.domain.normalization_operands import count_key_collisions, deduplication_operands
from diffiq.domain.normalization_prepare import NormalizationLimit, NormalizationLimits
from diffiq.domain.profiling import ProfileLimitError
from diffiq.domain.sources import Side
from diffiq.services.dataset_ingestion import DatasetIngestion, ParsedDataset
from diffiq.services.dataset_selection import DatasetSelection
from diffiq.services.normalization_analysis import (
    PreparationEvidence,
    PreparationPlan,
    excel_epoch,
    execute_plan,
    preview_blocked,
)


class DuplicateLimits(BaseModel):
    model_config = ConfigDict(frozen=True)

    work_bytes: PositiveInt = 256 * 1024 * 1024
    component_cells: PositiveInt = 4_000_000


@dataclass(frozen=True, slots=True)
class OriginalDuplicateStudy:
    version: UUID
    counts: OriginalDuplicates | None = None
    diagnostic: Diagnostic | None = None


@dataclass(frozen=True, slots=True)
class PreviewBasis:
    version: UUID
    revision: int
    config: DeduplicationConfig
    policy: PreparationErrorPolicy
    normalization: PreparationPlan


@dataclass(frozen=True, slots=True)
class DeduplicationPreview:
    basis: PreviewBasis
    audit: DeduplicationAudit[object] | None = None
    diagnostic: Diagnostic | None = None
    prepared: PreparationEvidence | None = None
    key_collisions: int = 0


@dataclass(frozen=True, slots=True)
class NormalizationPreview:
    plan: PreparationPlan
    revision: int
    policy: PreparationErrorPolicy
    evidence: PreparationEvidence | None = None
    blocked: bool = False
    diagnostic: Diagnostic | None = None


class DuplicateAnalysis:
    def __init__(
        self,
        selection: DatasetSelection,
        ingestion: DatasetIngestion,
        limits: DuplicateLimits,
        settings: Callable[[], DuplicateSettings],
        planner: Callable[[Side, bool], PreparationPlan],
        normalization_limits: NormalizationLimits,
    ) -> None:
        self._selection = selection
        self._ingestion = ingestion
        self._limits = limits
        self._settings = settings
        self._planner = planner
        self._normalization_limits = normalization_limits
        self._originals: dict[Side, OriginalDuplicateStudy] = {}
        self._previews: dict[Side, DeduplicationPreview] = {}
        self._revisions = dict.fromkeys(Side, 0)
        self._normalized: dict[Side, NormalizationPreview] = {}
        self._value_revisions = dict.fromkeys(Side, 0)
        self._active = False
        ingestion.on_dataset_invalidation(self._invalidate)

    def _invalidate(self, side: Side) -> None:
        self._originals.pop(side, None)
        self._invalidate_preview(side)
        self.normalization_changed(side, deduplication=False)
        other = Side.TARGET if side is Side.SOURCE else Side.SOURCE
        preview = self._previews.get(other)
        if preview is not None and preview.basis.normalization.additional is not None:
            self._invalidate_preview(other)
        normalization = self._normalized.get(other)
        if normalization is not None and normalization.plan.additional is not None:
            self.normalization_changed(other, deduplication=False)

    def _invalidate_preview(self, side: Side) -> None:
        self._previews.pop(side, None)
        self._revisions[side] += 1

    def normalization_changed(self, side: Side, *, deduplication: bool) -> None:
        with self._selection.locked():
            if deduplication:
                self._invalidate_preview(side)
            else:
                self._value_revisions[side] += 1
                self._normalized.pop(side, None)

    def settings_changed(self, previous: DuplicateSettings, current: DuplicateSettings) -> None:
        with self._selection.locked():
            for side in Side:
                before = previous.for_side(side).effective
                after = current.for_side(side).effective
                if before != after or (after.enabled and previous.errors != current.errors):
                    self._invalidate_preview(side)
                if previous.errors != current.errors:
                    self.normalization_changed(side, deduplication=False)

    def choices(self, side: Side) -> tuple[ColumnBinding, ...]:
        dataset = self._ingestion.get(side).dataset
        return column_choices(dataset) if dataset is not None else ()

    def original(self, side: Side) -> OriginalDuplicateStudy | None:
        with self._selection.locked():
            return self._originals.get(side)

    def analyze_original(self, side: Side) -> OriginalDuplicateStudy | None:
        with self._selection.locked():
            dataset = self._ingestion.get(side).dataset
            if dataset is None:
                raise ValueError("Ingest this dataset before analyzing original duplicates.")
            cached = self._originals.get(side)
            if cached is not None and cached.counts is not None:
                return cached
            self._start()

        study = None
        version = dataset.identity.version
        try:
            values = dataset.values
            self._admit(values)
            study = OriginalDuplicateStudy(
                version, original_duplicate_counts(values, excel_epoch(dataset))
            )
        except ProfileLimitError:
            study = OriginalDuplicateStudy(version, diagnostic=self._limit_diagnostic(side))
        except Exception:
            study = OriginalDuplicateStudy(
                version,
                diagnostic=Diagnostic(
                    "DUPLICATE_ANALYSIS_FAILED",
                    "Original duplicate analysis could not complete.",
                    side=side,
                ),
            )
        finally:
            with self._selection.locked():
                self._active = False
                if study is not None and self._ingestion.get(side).dataset is dataset:
                    self._originals[side] = study
                else:
                    study = None
        return study

    def current_preview(self, side: Side) -> DeduplicationPreview | None:
        with self._selection.locked():
            result = self._previews.get(side)
            return result if result is not None and self._is_current(side, result.basis) else None

    def _is_current(self, side: Side, basis: PreviewBasis) -> bool:
        return self._revisions[side] == basis.revision and self._same_plan(
            side, True, basis.normalization
        )

    def _same_plan(self, side: Side, deduplication: bool, expected: PreparationPlan) -> bool:
        try:
            return self._planner(side, deduplication) == expected
        except ValueError:
            return False

    def preview(self, side: Side) -> DeduplicationPreview | None:
        with self._selection.locked():
            state = self._ingestion.get(side)
            dataset = state.dataset
            if dataset is None or not state.ready:
                raise ValueError("Ingest this dataset and apply or discard parsing changes first.")
            settings = self._settings()
            config = settings.for_side(side).effective
            validate_config(config, column_choices(dataset))
            basis = PreviewBasis(
                dataset.identity.version,
                self._revisions[side],
                config,
                settings.errors,
                self._planner(side, True),
            )
            cached = self.current_preview(side)
            if cached is not None and cached.audit is not None:
                return cached
            self._start()

        preview = None
        try:
            values = dataset.values
            if config.enabled and config.basis is DuplicateBasis.EXACT:
                work = values
            elif config.enabled:
                ids = dict.fromkeys(
                    [item.internal_id for item in config.key]
                    + [item.column.internal_id for item in config.order]
                )
                work = values.select(list(ids))
            else:
                work = dataset.lineage.select("ingested_row")
            self._admit(work)
            preview = self._prepare_preview(basis, dataset)
        except NormalizationLimit as error:
            preview = DeduplicationPreview(
                basis, diagnostic=Diagnostic("NORMALIZATION_LIMIT", str(error), side=side)
            )
        except ProfileLimitError:
            preview = DeduplicationPreview(basis, diagnostic=self._limit_diagnostic(side))
        except PreparationPending as error:
            preview = DeduplicationPreview(
                basis,
                diagnostic=Diagnostic("DEDUPLICATION_PREPARATION_PENDING", str(error), side=side),
            )
        except Exception:
            preview = DeduplicationPreview(
                basis,
                diagnostic=Diagnostic(
                    "DEDUPLICATION_PREVIEW_FAILED",
                    "Deduplication preview could not complete.",
                    side=side,
                ),
            )
        finally:
            with self._selection.locked():
                self._active = False
                state = self._ingestion.get(side)
                if (
                    preview is not None
                    and state.dataset is dataset
                    and state.ready
                    and self._is_current(side, basis)
                ):
                    self._previews[side] = preview
                else:
                    preview = None
        return preview

    def _prepare_preview(self, basis: PreviewBasis, dataset: ParsedDataset) -> DeduplicationPreview:
        plan = basis.normalization
        config = basis.config
        epoch = excel_epoch(dataset)
        if not plan.strict_pairs and not any(rule.changes_values for rule in plan.primary.rules):
            return DeduplicationPreview(
                basis, prepare_deduplication(dataset, config, basis.policy, epoch=epoch)
            )
        prepared = execute_plan(plan, self._normalization_limits)
        if prepared.strict_check == "Blocked":
            return DeduplicationPreview(
                basis,
                prepared=prepared,
                diagnostic=Diagnostic(
                    "STRICT_SCHEMA_CONVERSION_FAILED",
                    "A required Strict schema conversion failed before deduplication.",
                    side=dataset.identity.side,
                ),
            )
        working = prepared.columns[0]
        return DeduplicationPreview(
            basis,
            prepare_deduplication(
                dataset,
                config,
                basis.policy,
                epoch=epoch,
                working=deduplication_operands(working, config, epoch),
            ),
            prepared=prepared,
            key_collisions=count_key_collisions(working, config.key, epoch),
        )

    def current_normalization(self, side: Side) -> NormalizationPreview | None:
        with self._selection.locked():
            result = self._normalized.get(side)
            if (
                result is not None
                and self._value_revisions[side] == result.revision
                and self._same_plan(side, False, result.plan)
            ):
                return result
            return None

    def preview_normalization(self, side: Side) -> NormalizationPreview | None:
        with self._selection.locked():
            plan = self._planner(side, False)
            revision = self._value_revisions[side]
            policy = self._settings().errors
            self._start()
        result = None
        try:
            evidence = execute_plan(plan, self._normalization_limits)
            result = NormalizationPreview(
                plan, revision, policy, evidence, preview_blocked(evidence, policy)
            )
        except NormalizationLimit as error:
            result = NormalizationPreview(
                plan,
                revision,
                policy,
                diagnostic=Diagnostic("NORMALIZATION_LIMIT", str(error), side=side),
            )
        except Exception:
            result = NormalizationPreview(
                plan,
                revision,
                policy,
                diagnostic=Diagnostic(
                    "NORMALIZATION_FAILED", "Normalization preview could not complete.", side=side
                ),
            )
        finally:
            with self._selection.locked():
                self._active = False
                if (
                    result is not None
                    and self._value_revisions[side] == revision
                    and self._same_plan(side, False, plan)
                ):
                    self._normalized[side] = result
                else:
                    result = None
        return result

    def _start(self) -> None:
        if self._active:
            raise ValueError("Wait for the active duplicate operation to finish.")
        self._active = True

    def _admit(self, values: pl.DataFrame) -> None:
        admit_duplicate_work(
            values, work_bytes=self._limits.work_bytes, component_cells=self._limits.component_cells
        )

    def _limit_diagnostic(self, side: Side) -> Diagnostic:
        return Diagnostic(
            "DUPLICATE_LIMIT",
            "Exact duplicate work exceeds its resource budget. Use a smaller input or scope.",
            side=side,
        )
