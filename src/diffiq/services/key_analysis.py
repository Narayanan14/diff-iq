"""Bounded, session-owned original key diagnostics and recommendations."""

from collections.abc import Callable
from dataclasses import dataclass
from itertools import combinations, islice

import polars as pl
from pydantic import BaseModel, ConfigDict, PositiveInt

from diffiq.domain.comparison import ComparisonMode, ComparisonSettings, ValidationBasis
from diffiq.domain.dataset import Diagnostic, ValueKind
from diffiq.domain.keys import (
    KeyColumn,
    OriginalKeyDiagnostics,
    compare_original_keys,
    project_key_column,
)
from diffiq.domain.mapping import ColumnBinding, ColumnPair, MappingReport
from diffiq.domain.profiling import ProfileLimitError
from diffiq.domain.schema import TypeFinding
from diffiq.domain.sources import Side
from diffiq.services.dataset_ingestion import DatasetIngestion, ParsedDataset
from diffiq.services.dataset_selection import DatasetSelection
from diffiq.services.ingestion_contracts import EffectiveExcelSettings

SINGLE_LIMIT = 12
COMPOSITE_POOL = 6
COMPOSITE_LIMIT = 12


class KeyLimits(BaseModel):
    model_config = ConfigDict(frozen=True)

    work_bytes: PositiveInt = 256 * 1024 * 1024
    component_cells: PositiveInt = 12_000_000


@dataclass(frozen=True, slots=True)
class KeyCandidate:
    pairs: tuple[ColumnPair, ...]
    diagnostics: OriginalKeyDiagnostics
    type_findings: tuple[TypeFinding, ...]

    @property
    def rank(self) -> tuple[float, ...]:
        data = self.diagnostics
        return (
            -self.type_findings.count(TypeFinding.DIFFERENT),
            min(data.source.singleton_percentage or 0, data.target.singleton_percentage or 0),
            -max(
                data.source.invalid / max(data.source.total, 1),
                data.target.invalid / max(data.target.total, 1),
            ),
            data.common,
            -len(self.pairs),
        )


@dataclass(frozen=True, slots=True)
class KeyStudy:
    basis: ValidationBasis
    candidates: tuple[KeyCandidate, ...] = ()
    available_pairs: int = 0
    diagnostic: Diagnostic | None = None


class KeyAnalysis:
    def __init__(
        self,
        owner: str,
        selection: DatasetSelection,
        ingestion: DatasetIngestion,
        settings: Callable[[], ComparisonSettings],
        mapping: Callable[[], MappingReport | None],
        limits: KeyLimits,
    ) -> None:
        self._owner = owner
        self._selection = selection
        self._ingestion = ingestion
        self._settings = settings
        self._mapping = mapping
        self._limits = limits
        self._studies: dict[bool, KeyStudy] = {}
        self._active = False
        ingestion.on_dataset_invalidation(self._invalidate)

    def _invalidate(self, side: Side) -> None:
        self._studies.clear()

    def _snapshot(self) -> tuple[ValidationBasis, ParsedDataset | None, ParsedDataset | None]:
        source = self._ingestion.get(Side.SOURCE).dataset
        target = self._ingestion.get(Side.TARGET).dataset
        settings = self._settings()
        original_settings = ComparisonSettings(
            mode=settings.mode, schema=settings.schema, mapping=settings.mapping, key=settings.key
        )
        return (
            ValidationBasis(
                self._owner,
                original_settings,
                source.identity.version if source is not None else None,
                target.identity.version if target is not None else None,
            ),
            source,
            target,
        )

    def current(self, *, recommend: bool = False) -> KeyStudy | None:
        with self._selection.locked():
            study = self._studies.get(recommend)
            return study if study is not None and self._snapshot()[0] == study.basis else None

    def run(self, *, recommend: bool = False) -> KeyStudy | None:
        with self._selection.locked():
            current = self.current(recommend=recommend)
            if current is not None and current.diagnostic is None:
                return current
            if self._active:
                raise ValueError("Wait for the active original key analysis to finish.")
            basis, source, target = self._snapshot()
            mapping = self._mapping()
            if (
                source is None
                or target is None
                or mapping is None
                or basis.settings.mode is not ComparisonMode.KEY_BASED
            ):
                raise ValueError(
                    "Ingest both datasets and complete their mapping in Key-based mode."
                )
            valid = tuple(item.pair for item in mapping.valid)
            chosen = basis.settings.key.pairs
            if not valid or (not recommend and (not chosen or not set(chosen) <= set(valid))):
                raise ValueError("Select current valid key pairs before analyzing original keys.")
            if recommend:
                requested = (
                    *((pair,) for pair in valid[:SINGLE_LIMIT]),
                    *islice(combinations(valid[:COMPOSITE_POOL], 2), COMPOSITE_LIMIT),
                )
            else:
                requested = (chosen,)
            self._active = True

        study = None
        try:
            candidates = self._evaluate(source, target, requested, dict(mapping.type_findings))
            study = KeyStudy(
                basis,
                tuple(sorted(candidates, key=lambda item: item.rank, reverse=True)),
                len(valid),
            )
        except ProfileLimitError:
            study = KeyStudy(
                basis,
                diagnostic=Diagnostic(
                    "KEY_LIMIT",
                    "Exact original key analysis exceeds its work budget. Select fewer components or ingest smaller inputs.",
                ),
            )
        except Exception:
            study = KeyStudy(
                basis,
                diagnostic=Diagnostic(
                    "KEY_ANALYSIS_FAILED",
                    "Original key analysis could not complete. Retry or review the input.",
                ),
            )
        finally:
            with self._selection.locked():
                self._active = False
                if study is not None and basis == self._snapshot()[0]:
                    self._studies[recommend] = study
        return self.current(recommend=recommend)

    def _evaluate(
        self,
        source: ParsedDataset,
        target: ParsedDataset,
        requested: tuple[tuple[ColumnPair, ...], ...],
        types: dict[ColumnPair, TypeFinding],
    ) -> list[KeyCandidate]:
        if (source.row_count + target.row_count) * sum(
            map(len, requested)
        ) > self._limits.component_cells:
            raise ProfileLimitError
        pairs = tuple(dict.fromkeys(pair for group in requested for pair in group))
        left_refs = tuple(dict.fromkeys(pair.source for pair in pairs))
        right_refs = tuple(dict.fromkeys(pair.target for pair in pairs))
        left = source.values.select(ref.internal_id for ref in left_refs)
        right = target.values.select(ref.internal_id for ref in right_refs)
        estimate = sum(self._estimate(frame) for frame in (left, right))
        if estimate > self._limits.work_bytes:
            raise ProfileLimitError
        left_keys = self._project(source, left_refs, left)
        right_keys = self._project(target, right_refs, right)
        return [
            KeyCandidate(
                group,
                compare_original_keys(
                    tuple(left_keys[pair.source] for pair in group),
                    tuple(right_keys[pair.target] for pair in group),
                ),
                tuple(types[pair] for pair in group),
            )
            for group in requested
        ]

    @staticmethod
    def _estimate(frame: pl.DataFrame) -> int:
        estimate = 5 * int(frame.estimated_size()) + frame.height * (96 * frame.width + 128)
        for column in frame:
            if column.dtype != pl.String:
                kind = column.struct.field("kind")
                temporal = kind.is_in(
                    [ValueKind.DATE, ValueKind.DATETIME, ValueKind.TIME, ValueKind.DURATION]
                )
                estimate += 5_000 * int(temporal.sum())
        return estimate

    @staticmethod
    def _project(
        dataset: ParsedDataset, refs: tuple[ColumnBinding, ...], frame: pl.DataFrame
    ) -> dict[ColumnBinding, KeyColumn]:
        settings = dataset.effective_settings
        epoch = settings.evidence.epoch if isinstance(settings, EffectiveExcelSettings) else "1900"
        return {ref: project_key_column(frame[ref.internal_id], epoch) for ref in refs}
