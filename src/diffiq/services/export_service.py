"""Authorized report generation and bounded session-owned artifact retention."""

from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from hashlib import sha256
from time import monotonic
from typing import Protocol
from uuid import UUID, uuid4

from diffiq.domain.reconciliation import ReconciliationResult
from diffiq.services.export_projection import (
    ProjectionLimitError,
    ReportPreview,
    ResolvedReport,
    resolve_report,
)
from diffiq.services.export_settings import ExportIntent, ReportFormat, ReportSection, safe_filename


class ExportStage(StrEnum):
    PLANNING = "planning"
    WRITING = "writing"
    VALIDATING = "validating"
    READY = "ready"
    FAILED = "failed"


class ExportFailure(StrEnum):
    BUSY = "busy"
    RESULT_UNAVAILABLE = "result_unavailable"
    INVALID_REQUEST = "invalid_request"
    RESOURCE_LIMIT = "resource_limit"
    INVALID_ARTIFACT = "invalid_artifact"
    WRITE_FAILED = "write_failed"
    SUPERSEDED = "superseded"


class ExportRejected(ValueError):
    def __init__(self, code: ExportFailure, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class ExportLimits:
    projection_bytes: int = 192 * 1024 * 1024
    selected_ids: int = 100_000
    working_bytes: int = 64 * 1024 * 1024
    artifact_bytes: int = 4 * 1024 * 1024
    bundle_bytes: int = 16 * 1024 * 1024
    simultaneous_bytes: int = 96 * 1024 * 1024
    file_count: int = 32
    deadline_seconds: float = 90

    def __post_init__(self) -> None:
        if (
            min(
                self.projection_bytes,
                self.selected_ids,
                self.working_bytes,
                self.artifact_bytes,
                self.bundle_bytes,
                self.simultaneous_bytes,
                self.file_count,
                self.deadline_seconds,
            )
            <= 0
        ):
            raise ValueError("Export budgets must be positive.")


@dataclass(frozen=True, slots=True)
class WriterEstimate:
    working_bytes: int
    artifact_bytes: int
    largest_artifact_bytes: int
    files: int


@dataclass(frozen=True, slots=True)
class Artifact:
    id: UUID
    name: str
    size: int
    checksum: str


@dataclass(frozen=True, slots=True)
class ArtifactBundle:
    generation_id: UUID
    intent: ExportIntent
    preview: ReportPreview
    generated_at: datetime
    artifacts: tuple[Artifact, ...]
    outdated: bool = False


@dataclass(frozen=True, slots=True)
class ExportState:
    stage: ExportStage
    generation_id: UUID | None = None
    bundle: ArtifactBundle | None = None
    failure: ExportFailure | None = None
    message: str | None = None


@dataclass(frozen=True, slots=True)
class ReportInput:
    preview: ReportPreview
    generated_at: datetime
    filename: str
    batches: Callable[..., Iterator[tuple[object, ...]]]
    generation_id: UUID
    checkpoint: Callable[[], None]


@dataclass(frozen=True, slots=True)
class _StoredArtifact:
    info: Artifact
    content: bytes = field(repr=False)


class ArtifactSink:
    """Meter candidate output before retaining it, with one sequential writer."""

    def __init__(
        self, checkpoint: Callable[[], None], limits: ExportLimits, estimate: WriterEstimate
    ) -> None:
        self._checkpoint = checkpoint
        self._limits = limits
        self._estimate = estimate
        self._files: list[_StoredArtifact] = []
        self._total = 0
        self._writing = False
        self._rejection: ExportFailure | None = None

    def checkpoint(self) -> None:
        """Writers call between bounded native work units."""
        self._checkpoint()

    def staged(self) -> tuple[tuple[Artifact, bytes], ...]:
        """Read closed candidate files for packaging without copying their contents."""
        return tuple((item.info, item.content) for item in self._finish())

    def check_working_bytes(self, size: int) -> None:
        self.checkpoint()
        if size > self._estimate.working_bytes:
            raise ExportRejected(
                ExportFailure.RESOURCE_LIMIT,
                "The writer exceeded its working budget. Select less detail or another format.",
            )

    @contextmanager
    def file(self, name: str) -> Iterator[Callable[[bytes], None]]:
        self.checkpoint()
        safe_filename(name)
        if self._writing or any(
            item.info.name.casefold() == name.casefold() for item in self._files
        ):
            raise ExportRejected(
                ExportFailure.INVALID_ARTIFACT,
                "Use distinct artifact names and close each before the next.",
            )
        if len(self._files) >= min(self._limits.file_count, self._estimate.files):
            raise ExportRejected(
                ExportFailure.RESOURCE_LIMIT, "The writer exceeded the admitted file count."
            )
        self._writing = True
        candidate = bytearray()
        digest = sha256()

        open_file = True

        def write(block: bytes) -> None:
            if not open_file or not isinstance(block, bytes):
                raise ValueError("Write byte blocks only while the file is open.")
            self.checkpoint()
            size = len(candidate) + len(block)
            file_budget = min(self._limits.artifact_bytes, self._estimate.largest_artifact_bytes)
            bundle_budget = min(self._limits.bundle_bytes, self._estimate.artifact_bytes)
            if size > file_budget or self._total + size > bundle_budget:
                self._rejection = ExportFailure.RESOURCE_LIMIT
                reason = (
                    f"{name} exceeded the per-file export budget."
                    if size > file_budget
                    else "The report exceeded the combined export bundle budget."
                )
                raise ExportRejected(
                    ExportFailure.RESOURCE_LIMIT,
                    reason + " Select less detail or choose another format.",
                )
            candidate.extend(block)
            digest.update(block)

        try:
            yield write
            if not candidate:
                raise ExportRejected(ExportFailure.INVALID_ARTIFACT, "A generated file was empty.")
            info = Artifact(uuid4(), name, len(candidate), digest.hexdigest())
            self._files.append(_StoredArtifact(info, bytes(candidate)))
            self._total += info.size
        except BaseException:
            if self._rejection is None:
                self._rejection = ExportFailure.INVALID_ARTIFACT
            raise
        finally:
            open_file = False
            candidate.clear()
            self._writing = False

    def _finish(self) -> tuple[_StoredArtifact, ...]:
        if self._rejection is not None:
            raise ExportRejected(self._rejection, "The staged report could not be completed.")
        if self._writing or not self._files:
            raise ExportRejected(
                ExportFailure.INVALID_ARTIFACT, "No complete artifacts were generated."
            )
        return tuple(self._files)


class ReportWriter(Protocol):
    format: ReportFormat

    def estimate(self, preview: ReportPreview) -> WriterEstimate: ...

    def write(
        self, report: ReportInput, sink: ArtifactSink
    ) -> tuple[tuple[ReportSection, int, int], ...]:
        """Return emitted section counts and nested contributor counts."""
        ...

    def validate(self, report: ReportInput, artifacts: tuple[tuple[Artifact, bytes], ...]) -> None:
        """Raise on invalid format, completeness, or output protections."""
        ...


type ResultLookup = Callable[[UUID], tuple[ReconciliationResult, bool, bool]]


class ExportService:
    """A single session owns the service and its authoritative result lookup."""

    def __init__(
        self,
        lock: Callable[[], AbstractContextManager[object]],
        lookup: ResultLookup,
        limits: ExportLimits = ExportLimits(),
        *,
        writers: Iterable[ReportWriter] = (),
    ) -> None:
        self._lock = lock
        self._lookup = lookup
        self._limits = limits
        self._writers = {writer.format: writer for writer in writers}
        self._active: UUID | None = None
        self._settings: ExportIntent | None = None
        self._bundle: ArtifactBundle | None = None
        self._files: tuple[_StoredArtifact, ...] = ()
        self._revocation = 0

    @property
    def active(self) -> bool:
        with self._lock():
            return self._active is not None

    def revoke(self) -> None:
        with self._lock():
            self._revocation += 1
            self._bundle = None
            self._files = ()
            self._settings = None

    def settings_changed(self, intent: ExportIntent | None) -> None:
        with self._lock():
            if intent is not None:
                self._lookup(intent.execution_id)
            self._settings = intent

    def bundle(self) -> ArtifactBundle | None:
        with self._lock():
            item = self._bundle
            if item is None:
                return None
            self._lookup(item.intent.execution_id)
            return ArtifactBundle(
                item.generation_id,
                item.intent,
                item.preview,
                item.generated_at,
                item.artifacts,
                item.intent != self._settings,
            )

    def _plan(self, intent: ExportIntent) -> ResolvedReport:
        with self._lock():
            try:
                result, current, previous = self._lookup(intent.execution_id)
            except ValueError:
                raise ExportRejected(
                    ExportFailure.RESULT_UNAVAILABLE,
                    "The selected result is unavailable. Select a retained result.",
                ) from None
        try:
            return resolve_report(
                result,
                intent,
                current=current,
                previous_success=previous,
                max_ids=self._limits.selected_ids,
                max_projection_bytes=self._limits.projection_bytes,
            )
        except ProjectionLimitError as exc:
            raise ExportRejected(ExportFailure.RESOURCE_LIMIT, str(exc)) from None
        except ValueError:
            raise ExportRejected(
                ExportFailure.INVALID_REQUEST,
                "The selected report settings or scope are invalid. Review the report configuration.",
            ) from None
        except Exception:
            raise ExportRejected(
                ExportFailure.WRITE_FAILED,
                "The report scope could not be resolved.",
            ) from None

    def preview(self, intent: ExportIntent) -> ReportPreview:
        with self._lock():
            if self._active is not None:
                raise ExportRejected(
                    ExportFailure.BUSY, "Wait for the active export before previewing."
                )
            return self._plan(intent).preview

    def generate(
        self,
        intent: ExportIntent,
        writer: ReportWriter | None = None,
        *,
        expected: ReportPreview | None = None,
        on_stage: Callable[[ExportStage], None] | None = None,
    ) -> ExportState:
        with self._lock():
            if self._active is not None:
                return ExportState(
                    ExportStage.FAILED,
                    failure=ExportFailure.BUSY,
                    message="Wait for the active export to finish.",
                )
            generation_id = uuid4()
            self._active = generation_id
            self._settings = intent
            revision = self._revocation
            retained = sum(item.info.size for item in self._files)
        deadline = monotonic() + self._limits.deadline_seconds

        def checkpoint() -> None:
            if monotonic() > deadline:
                raise ExportRejected(
                    ExportFailure.RESOURCE_LIMIT, "The export exceeded its generation deadline."
                )
            with self._lock():
                if revision != self._revocation:
                    raise ExportRejected(
                        ExportFailure.SUPERSEDED, "The result changed during export."
                    )

        def stage(value: ExportStage) -> None:
            checkpoint()
            if on_stage is not None:
                on_stage(value)

        try:
            stage(ExportStage.PLANNING)
            if writer is None:
                writer = self._writers.get(intent.settings.format)
            if writer is None or writer.format is not intent.settings.format:
                raise ExportRejected(
                    ExportFailure.INVALID_REQUEST, "Choose an available report format."
                )
            plan = self._plan(intent)
            if expected is not None and expected != plan.preview:
                raise ExportRejected(
                    ExportFailure.SUPERSEDED,
                    "The export preview changed. Refresh it and try again.",
                )
            estimate = writer.estimate(plan.preview)
            self._admit(estimate, retained)

            def batches(
                section: ReportSection, *, contributors: bool = False, batch_size: int = 16
            ) -> Iterator[tuple[object, ...]]:
                for batch in plan.batches(
                    section, contributors=contributors, batch_size=batch_size
                ):
                    checkpoint()
                    yield batch

            generated = datetime.now(UTC)
            meta = plan.preview.metadata
            report = ReportInput(
                plan.preview,
                generated,
                intent.settings.default_name(meta.report_type, meta.executed_at, generated),
                batches,
                generation_id,
                checkpoint,
            )
            stage(ExportStage.WRITING)
            sink = ArtifactSink(checkpoint, self._limits, estimate)
            counts = writer.write(report, sink)
            stage(ExportStage.VALIDATING)
            if counts != plan.preview.expected_counts():
                raise ExportRejected(
                    ExportFailure.INVALID_ARTIFACT,
                    "Written section counts differ from the report preview.",
                )
            files = sink._finish()
            writer.validate(report, tuple((item.info, item.content) for item in files))
            with self._lock():
                checkpoint()
                self._lookup(intent.execution_id)
                if intent != self._settings:
                    raise ExportRejected(
                        ExportFailure.SUPERSEDED,
                        "The export settings changed. Generate a new report.",
                    )
                bundle = ArtifactBundle(
                    generation_id,
                    intent,
                    plan.preview,
                    generated,
                    tuple(item.info for item in files),
                )
                self._files, self._bundle = files, bundle
            return ExportState(ExportStage.READY, generation_id, bundle)
        except ExportRejected as exc:
            return ExportState(
                ExportStage.FAILED, generation_id, failure=exc.code, message=str(exc)
            )
        except Exception:
            return ExportState(
                ExportStage.FAILED,
                generation_id,
                failure=ExportFailure.WRITE_FAILED,
                message="Report generation failed. Retry or choose a smaller report.",
            )
        finally:
            with self._lock():
                self._active = None

    def _admit(self, estimate: WriterEstimate, retained: int) -> None:
        limits = self._limits
        if (
            not 0 <= estimate.working_bytes <= limits.working_bytes
            or not 1 <= estimate.files <= limits.file_count
            or not 0
            < estimate.largest_artifact_bytes
            <= min(estimate.artifact_bytes, limits.artifact_bytes)
            or estimate.artifact_bytes > limits.bundle_bytes
            or retained
            + estimate.working_bytes
            + estimate.artifact_bytes
            + 4 * estimate.largest_artifact_bytes
            > limits.simultaneous_bytes
        ):
            raise ExportRejected(
                ExportFailure.RESOURCE_LIMIT,
                "The report exceeds export capacity. Reduce the selected detail.",
            )

    def download(self, generation_id: UUID, artifact_id: UUID) -> tuple[Artifact, bytes]:
        with self._lock():
            bundle = self.bundle()
            if bundle is not None and bundle.generation_id == generation_id:
                for item in self._files:
                    if item.info.id == artifact_id:
                        return item.info, item.content
            raise ExportRejected(
                ExportFailure.RESULT_UNAVAILABLE, "The export file is unavailable in this session."
            )
