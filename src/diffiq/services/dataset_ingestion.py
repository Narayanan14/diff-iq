"""Explicit per-side ingestion operations and publication fencing."""

from collections.abc import Callable
from contextlib import AbstractContextManager, ExitStack
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Protocol
from uuid import uuid4

from diffiq.domain.dataset import Dataset, DatasetIdentity, Diagnostic
from diffiq.domain.sources import Side, SourceFormat
from diffiq.services.dataset_selection import DatasetSelection, Selection
from diffiq.services.ingestion_contracts import (
    DelimitedSettings,
    DelimiterMethod,
    EffectiveDelimitedSettings,
    IngestionError,
)

ParsedDataset = Dataset[EffectiveDelimitedSettings]
DelimitedParser = Callable[[bytes, DatasetIdentity, DelimitedSettings], ParsedDataset]


class OriginalResources(Protocol):
    def pin(self, owner: str, handle: str) -> AbstractContextManager[bytes]: ...


class AttemptStatus(StrEnum):
    PARSING = "parsing"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SUPERSEDED = "superseded"


class _Action(StrEnum):
    INGEST = "ingest"
    APPLY = "apply"
    RETRY = "retry"


@dataclass(frozen=True, slots=True)
class IngestionAttempt:
    identity: DatasetIdentity
    status: AttemptStatus
    diagnostic: Diagnostic | None = None


@dataclass(frozen=True, slots=True)
class IngestionState:
    draft: DelimitedSettings
    applied: DelimitedSettings | None = None
    applied_revision: int = 0
    attempt: IngestionAttempt | None = None
    dataset: ParsedDataset | None = None

    @property
    def has_unapplied_changes(self) -> bool:
        return self.applied is not None and self.applied != self.draft

    @property
    def ready(self) -> bool:
        return self.dataset is not None and not self.has_unapplied_changes


class DatasetIngestion:
    def __init__(
        self,
        owner: str,
        selection: DatasetSelection,
        resources: OriginalResources,
        parse_delimited: DelimitedParser,
    ) -> None:
        self._owner = owner
        self._selection = selection
        self._resources = resources
        self._parse_delimited = parse_delimited
        self._states: dict[Side, IngestionState] = {}
        self._active: set[Side] = set()
        self._selection.on_input_change(self._invalidate)

    def _invalidate(self, side: Side) -> None:
        # An admitted worker retains its lease until terminal, even if its slot is retired.
        self._states.pop(side, None)

    def _get(self, side: Side, selection: Selection) -> IngestionState:
        if side in self._states:
            return self._states[side]
        delimiter = selection.delimiter
        return IngestionState(
            DelimitedSettings(
                delimiter=delimiter,
                delimiter_method=DelimiterMethod.MANUAL if delimiter else DelimiterMethod.AUTOMATIC,
            )
        )

    def get(self, side: Side) -> IngestionState:
        with self._selection.locked():
            return self._get(side, self._selection.get(side))

    @property
    def ready(self) -> bool:
        with self._selection.locked():
            return self._selection.ready and all(self.get(side).ready for side in Side)

    def set_draft(self, side: Side, settings: DelimitedSettings) -> None:
        with self._selection.locked():
            selection = self._selection.get(side)
            self._require_delimited(side, selection)
            self._states[side] = replace(self._get(side, selection), draft=settings)

    def discard_draft(self, side: Side) -> None:
        with self._selection.locked():
            selection = self._selection.get(side)
            self._require_delimited(side, selection)
            current = self._get(side, selection)
            if current.applied is not None:
                self._states[side] = replace(current, draft=current.applied)
            else:
                self._states.pop(side, None)

    def ingest(self, side: Side) -> IngestionAttempt:
        return self._run(side, _Action.INGEST)

    def apply_and_reingest(self, side: Side) -> IngestionAttempt:
        return self._run(side, _Action.APPLY)

    def retry(self, side: Side) -> IngestionAttempt:
        return self._run(side, _Action.RETRY)

    def _run(self, side: Side, action: _Action) -> IngestionAttempt:
        with ExitStack() as resources:
            with self._selection.locked():
                selection = self._selection.get(side)
                self._require_delimited(side, selection)
                upload = selection.upload
                assert upload is not None
                state = self._get(side, selection)
                self._validate_command(side, state, action)
                try:
                    content = resources.enter_context(
                        self._resources.pin(self._owner, upload.handle)
                    )
                except (PermissionError, KeyError):
                    raise self._error(
                        side, "UPLOAD_UNAVAILABLE", "Select the file again."
                    ) from None
                revision = state.applied_revision + (action is not _Action.RETRY)
                identity = DatasetIdentity(
                    uuid4(),
                    side,
                    upload.source_format,
                    upload.handle,
                    upload.sha256,
                    upload.original_filename or upload.filename,
                    upload.size_bytes,
                    selection.revision,
                    revision,
                    selection.worksheet,
                    selection.worksheet_revision,
                )
                applied = state.draft
                attempt = IngestionAttempt(identity, AttemptStatus.PARSING)
                self._states[side] = IngestionState(applied, applied, revision, attempt)
                self._active.add(side)

            dataset = None
            failure = Diagnostic(
                "INGESTION_FAILED",
                "Ingestion could not complete. Retry or replace the file.",
                side=side,
                worksheet=identity.worksheet,
            )
            terminal = replace(attempt, status=AttemptStatus.FAILED, diagnostic=failure)
            try:
                dataset = self._parse_delimited(content, identity, applied)
                if dataset.identity != identity or dataset.effective_settings.requested != applied:
                    raise ValueError("Parser returned a different dataset identity.")
                terminal = replace(attempt, status=AttemptStatus.SUCCEEDED)
            except IngestionError as error:
                terminal = replace(
                    attempt,
                    status=AttemptStatus.FAILED,
                    diagnostic=replace(error.diagnostic, side=side, worksheet=identity.worksheet),
                )
            except Exception:
                # A reader failure must not expose uploaded content or an internal exception.
                pass
            finally:
                # Even interruption releases the active admission and its upload lease.
                with self._selection.locked():
                    self._active.remove(side)
                    latest = self._states.get(side)
                    published = latest is not None and latest.attempt == attempt
                    if latest is not None and published:
                        self._states[side] = replace(
                            latest,
                            attempt=terminal,
                            dataset=dataset if terminal.status is AttemptStatus.SUCCEEDED else None,
                        )
            return terminal if published else replace(attempt, status=AttemptStatus.SUPERSEDED)

    def _validate_command(self, side: Side, state: IngestionState, action: _Action) -> None:
        if side in self._active:
            raise self._error(side, "INGESTION_ACTIVE", "Wait for the active ingestion to finish.")
        if action is _Action.INGEST and state.applied is not None:
            raise self._error(
                side, "ALREADY_APPLIED", "Apply changes or retry the last failed attempt."
            )
        if action is _Action.APPLY and not state.has_unapplied_changes:
            raise self._error(
                side, "NO_DRAFT_CHANGES", "Change the parsing settings before applying."
            )
        if action is _Action.RETRY and (
            state.has_unapplied_changes
            or state.attempt is None
            or state.attempt.status is not AttemptStatus.FAILED
        ):
            raise self._error(
                side, "RETRY_UNAVAILABLE", "Apply changed settings or select a failed attempt."
            )

    @classmethod
    def _require_delimited(cls, side: Side, selection: Selection) -> None:
        if selection.upload is None or not selection.ready:
            raise cls._error(side, "SELECTION_UNAVAILABLE", "Select a valid file first.")
        if selection.upload.source_format is not SourceFormat.DELIMITED:
            raise cls._error(
                side, "FORMAT_UNAVAILABLE", "This ingestion path handles delimited text."
            )

    @staticmethod
    def _error(side: Side, code: str, message: str) -> IngestionError:
        return IngestionError(Diagnostic(code, message, side=side))
