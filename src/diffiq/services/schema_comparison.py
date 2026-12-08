"""Session-owned schema evidence, using current immutable dataset versions."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from sys import getsizeof
from uuid import UUID

from pydantic import BaseModel, ConfigDict, PositiveInt

from diffiq.domain.dataset import Diagnostic
from diffiq.domain.schema import SchemaBasis, SchemaReport, SchemaSettings, compare_schemas
from diffiq.domain.schema_inference import TypeEvidence, infer_schema
from diffiq.domain.sources import Side
from diffiq.services.dataset_ingestion import DatasetIngestion, ParsedDataset
from diffiq.services.dataset_selection import DatasetSelection


class SchemaLimits(BaseModel):
    model_config = ConfigDict(frozen=True)

    work_bytes: PositiveInt = 256 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class SchemaState:
    basis: SchemaBasis | None = None
    report: SchemaReport | None = None
    diagnostic: Diagnostic | None = None
    busy: bool = False


class _SchemaLimitError(ValueError):
    pass


class SchemaComparison:
    def __init__(
        self,
        selection: DatasetSelection,
        ingestion: DatasetIngestion,
        settings: Callable[[], SchemaSettings],
        limits: SchemaLimits,
        infer: Callable[[ParsedDataset], Mapping[str, TypeEvidence]] = infer_schema,
    ) -> None:
        self._selection = selection
        self._ingestion = ingestion
        self._settings = settings
        self._limits = limits
        self._infer = infer
        self._types: dict[Side, tuple[UUID, Mapping[str, TypeEvidence]]] = {}
        self._state = SchemaState()
        self._active = False
        ingestion.on_dataset_invalidation(self._invalidate_side)

    def _invalidate_side(self, side: Side) -> None:
        self._types.pop(side, None)
        self._state = SchemaState()

    def _datasets(self) -> tuple[ParsedDataset | None, ParsedDataset | None]:
        return self._ingestion.get(Side.SOURCE).dataset, self._ingestion.get(Side.TARGET).dataset

    def _basis(
        self, source: ParsedDataset | None, target: ParsedDataset | None
    ) -> SchemaBasis | None:
        if source is None or target is None:
            return None
        return SchemaBasis(source.identity.version, target.identity.version, self._settings())

    def current(self) -> SchemaState:
        with self._selection.locked():
            basis = self._basis(*self._datasets())
            state = self._state if self._state.basis == basis else SchemaState(basis=basis)
            return replace(state, busy=self._active)

    def refresh(self, *, retry: bool = False) -> SchemaState:
        with self._selection.locked():
            source, target = self._datasets()
            if source is None or target is None:
                return self.current()
            basis = SchemaBasis(source.identity.version, target.identity.version, self._settings())
            if self._active or (
                self._state.basis == basis and (self._state.report is not None or not retry)
            ):
                return self.current()
            cached = self._types.copy()
            self._active = True

        result = SchemaState(basis=basis)
        try:
            name_work = 8 * sum(
                getsizeof(column.label)
                for dataset in (source, target)
                for column in dataset.columns
            )
            if name_work > self._limits.work_bytes:
                raise _SchemaLimitError
            for side, dataset in ((Side.SOURCE, source), (Side.TARGET, target)):
                existing = cached.get(side)
                if existing is not None and existing[0] == dataset.identity.version:
                    continue
                # Inference works one column at a time. Account conservatively for
                # frame buffers, expression output and temporary working memory.
                estimate = name_work + 3 * dataset.values.estimated_size() + dataset.row_count * 32
                if estimate > self._limits.work_bytes:
                    raise _SchemaLimitError
                cached[side] = dataset.identity.version, dict(self._infer(dataset))
            report = compare_schemas(
                basis,
                source.columns,
                target.columns,
                cached[Side.SOURCE][1],
                cached[Side.TARGET][1],
            )
            result = SchemaState(basis=basis, report=report)
        except _SchemaLimitError:
            result = SchemaState(
                basis,
                diagnostic=Diagnostic(
                    "SCHEMA_LIMIT",
                    "Full schema inference exceeds the work budget. Ingest a smaller dataset.",
                ),
            )
        except Exception:
            result = SchemaState(
                basis,
                diagnostic=Diagnostic(
                    "SCHEMA_FAILED",
                    "Schema comparison could not complete. Retry or review the inputs.",
                ),
            )
        finally:
            with self._selection.locked():
                self._active = False
                current = self._datasets()
                for side, active_dataset in zip(Side, current, strict=True):
                    item = cached.get(side)
                    if (
                        active_dataset is not None
                        and item is not None
                        and item[0] == active_dataset.identity.version
                    ):
                        self._types[side] = item
                if self._basis(*current) == basis:
                    self._state = result
        return self.current()
