"""R01 admission through R02 lifecycle, with real originals and resource leases."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, replace
from threading import Event

import polars as pl
import pytest

from diffiq.domain.sources import Side, SourceFormat
from diffiq.infrastructure.session_resources import SessionResources
from diffiq.ingestion.delimited import inspect_delimited
from diffiq.ingestion.delimited_parser import parse_delimited
from diffiq.ingestion.excel import inspect_excel
from diffiq.services.dataset_ingestion import AttemptStatus, DatasetIngestion
from diffiq.services.dataset_selection import DatasetSelection, UploadLimits
from diffiq.services.ingestion_contracts import (
    DelimitedSettings,
    DelimiterMethod,
    Encoding,
    IngestionError,
)

SOURCE = Side.SOURCE
TARGET = Side.TARGET
MANUAL = DelimitedSettings(delimiter_method=DelimiterMethod.MANUAL, delimiter=",")
OWNER = "synthetic-owner"


def make_session(parser=parse_delimited, limits=None, *, owner=OWNER):
    resources = SessionResources(owner)
    selection = DatasetSelection(
        owner,
        resources,
        {SourceFormat.DELIMITED: inspect_delimited, SourceFormat.EXCEL: inspect_excel},
        limits or UploadLimits(),
    )
    return selection, DatasetIngestion(owner, selection, resources, parser), resources


def select(service, side, data, name="synthetic.csv"):
    service.submit(side, SourceFormat.DELIMITED, name, data)


def test_explicit_operations_preserve_original_versions_and_opposite_side():
    selection, service, resources = make_session()
    original = b"ID,Text\n00123,Original\n"
    select(selection, SOURCE, original, "../input<S>.csv")
    select(selection, TARGET, b"Independent\tTarget\nx\ty\n", "independent.tsv")
    selection.set_delimiter(TARGET, selection.get(TARGET).revision, "\t")
    assert service.get(SOURCE).dataset is None
    assert service.get(SOURCE).attempt is None
    assert not service.ready

    first_attempt = service.ingest(SOURCE)
    assert first_attempt.status is AttemptStatus.SUCCEEDED
    assert service.ingest(TARGET).status is AttemptStatus.SUCCEEDED
    first = service.get(SOURCE).dataset
    other = service.get(TARGET)
    assert service.ready
    meta = selection.get(SOURCE).upload
    assert first.identity.sha256 == meta.sha256
    assert first.identity.upload_handle == meta.handle
    assert first.identity.original_filename == "input<S>.csv"
    assert meta.filename == "input_S_.csv"
    assert resources.read(OWNER, meta.handle) is original
    assert first.identity.side is SOURCE
    assert first.identity.selection_revision == selection.get(SOURCE).revision
    assert first.values.rows() == [("00123", "Original")]
    assert other.dataset.values.rows() == [("x", "y")]

    draft = replace(MANUAL, delimiter=None)
    service.set_draft(SOURCE, draft)
    assert service.get(SOURCE).dataset is first
    assert service.get(SOURCE).has_unapplied_changes and not service.ready
    assert service.get(TARGET) is other
    service.discard_draft(SOURCE)
    assert service.ready and service.get(SOURCE).dataset is first
    with pytest.raises(IngestionError, match="before applying"):
        service.apply_and_reingest(SOURCE)

    service.set_draft(SOURCE, draft)
    assert service.apply_and_reingest(SOURCE).status is AttemptStatus.SUCCEEDED
    second = service.get(SOURCE).dataset
    assert second.identity.version != first.identity.version
    assert second.identity.applied_revision == first.identity.applied_revision + 1
    assert second.identity.upload_handle == first.identity.upload_handle
    assert first.values.rows() == [("00123", "Original")]
    assert second.values.rows() == [("00123,Original",)]
    assert service.ready and service.get(TARGET) is other

    released = second.identity.upload_handle
    selection.remove(SOURCE)
    assert service.get(SOURCE).dataset is None and not service.ready
    assert service.get(TARGET) is other
    with pytest.raises(KeyError):
        resources.read(OWNER, released)


def test_failed_reingestion_has_no_fallback_and_can_retry_original_with_same_revision():
    selection, service, resources = make_session()
    select(selection, SOURCE, b"a,b\n1,2\n")
    service.set_draft(SOURCE, MANUAL)
    assert service.ingest(SOURCE).status is AttemptStatus.SUCCEEDED
    previous = service.get(SOURCE).dataset
    service.set_draft(SOURCE, replace(MANUAL, header_row=20))
    failure = service.apply_and_reingest(SOURCE)
    assert failure.status is AttemptStatus.FAILED
    assert failure.diagnostic.code == "HEADER_NOT_FOUND" and failure.diagnostic.side is SOURCE
    assert service.get(SOURCE).dataset is None and not service.get(SOURCE).ready
    assert resources.read(OWNER, previous.identity.upload_handle) == b"a,b\n1,2\n"
    retry = service.retry(SOURCE)
    assert retry.identity.version != failure.identity.version
    assert retry.identity.applied_revision == failure.identity.applied_revision
    assert retry.status is AttemptStatus.FAILED
    service.set_draft(SOURCE, MANUAL)
    with pytest.raises(IngestionError, match="Apply changed settings"):
        service.retry(SOURCE)
    assert service.apply_and_reingest(SOURCE).status is AttemptStatus.SUCCEEDED
    assert previous.values.rows() == service.get(SOURCE).dataset.values.rows()


@pytest.mark.parametrize("replace_in_flight", [False, True])
def test_stale_completion_cannot_publish_or_leak_a_pinned_original(replace_in_flight):
    started, release = Event(), Event()

    def delayed(content, identity, options):
        if identity.side is SOURCE and content == b"a,b\n1,2\n":
            started.set()
            assert release.wait(10)
        return parse_delimited(content, identity, options)

    selection, service, resources = make_session(delayed)
    content = b"a,b\n1,2\n"
    select(selection, SOURCE, content)
    select(selection, TARGET, b"a,b\nx,y\n")
    old = selection.get(SOURCE).upload.handle
    with ThreadPoolExecutor(max_workers=1) as worker:
        pending = worker.submit(service.ingest, SOURCE)
        try:
            assert started.wait(10)
            assert service.get(SOURCE).attempt.status is AttemptStatus.PARSING
            assert service.get(SOURCE).dataset is None
            assert service.ingest(TARGET).status is AttemptStatus.SUCCEEDED
            with pytest.raises(IngestionError, match="active ingestion"):
                service.ingest(SOURCE)
            selection.remove(SOURCE)
            assert resources.size_bytes == len(content) * 2
            with pytest.raises(KeyError):
                resources.read(OWNER, old)
            if replace_in_flight:
                select(selection, SOURCE, b"a,b\n3,4\n")
                assert service.get(SOURCE).attempt is None
                with pytest.raises(IngestionError, match="active ingestion"):
                    service.ingest(SOURCE)
        finally:
            release.set()
        assert pending.result(timeout=10).status is AttemptStatus.SUPERSEDED
    assert service.get(SOURCE).dataset is None
    assert service.get(TARGET).dataset.values.rows() == [("x", "y")]
    assert resources.size_bytes == len(content) * (2 if replace_in_flight else 1)
    if replace_in_flight:
        assert service.ingest(SOURCE).status is AttemptStatus.SUCCEEDED
        assert service.get(SOURCE).dataset.values.rows() == [("3", "4")]


def test_admitted_replacement_accounts_for_retired_lease_and_releases_on_failure():
    started, complete = Event(), Event()
    raw = b"a,b\n1,2\n"

    def fail(content, identity, options):
        started.set()
        assert complete.wait(10)
        raise RuntimeError("sensitive raw value")

    selection, service, resources = make_session(
        fail, UploadLimits(per_file_bytes=len(raw), combined_bytes=len(raw))
    )
    select(selection, SOURCE, raw)
    with ThreadPoolExecutor(max_workers=1) as worker:
        pending = worker.submit(service.ingest, SOURCE)
        try:
            assert started.wait(10)
            select(selection, SOURCE, raw, "new.csv")
            assert "total at most" in selection.get(SOURCE).error
        finally:
            complete.set()
        assert pending.result(timeout=10).status is AttemptStatus.SUPERSEDED
    assert resources.size_bytes == 0


def test_cross_session_reads_and_pins_fail_before_invoking_parser():
    selection, _, resources = make_session()
    select(selection, SOURCE, b"a,b\n1,2\n")
    handle = selection.get(SOURCE).upload.handle
    with pytest.raises(PermissionError):
        with resources.pin("not-owner", handle):
            pytest.fail("A foreign session should never acquire the bytes.")
    unauthorized = DatasetIngestion("not-owner", selection, resources, parse_delimited)
    with pytest.raises(IngestionError, match="Select the file again"):
        unauthorized.ingest(SOURCE)
    assert unauthorized.get(SOURCE).attempt is None


def test_snapshot_frame_clones_do_not_allow_in_place_changes():
    selection, service, _ = make_session()
    select(selection, SOURCE, b"a,b\n1,2\n")
    service.ingest(SOURCE)
    dataset = service.get(SOURCE).dataset
    exposed = dataset.values
    exposed.replace_column(0, pl.Series("column_1", ["mutated"]))
    lineage = dataset.lineage
    lineage.replace_column(0, pl.Series("record_id", [999]))
    assert dataset.values.rows() == [("1", "2")]
    assert dataset.lineage["record_id"].to_list() == [2]
    with pytest.raises(FrozenInstanceError):
        dataset.identity.original_filename = "different.csv"


def test_controlled_diagnostic_does_not_render_original_text_or_internal_exception(caplog):
    def fail(content, identity, options):
        raise OSError("SYNTHETIC_PRIVATE_VALUE")

    selection, service, resources = make_session(fail)
    original = b"header,title\nSYNTHETIC_PRIVATE_VALUE,2\n"
    select(selection, SOURCE, original)
    attempt = service.ingest(SOURCE)
    assert attempt.status is AttemptStatus.FAILED
    assert attempt.diagnostic.code == "INGESTION_FAILED"
    assert "SYNTHETIC_PRIVATE_VALUE" not in attempt.diagnostic.message + caplog.text
    assert resources.size_bytes == len(original)


def test_r01_bomless_admission_and_r02_nul_retry_share_the_owner_original():
    selection, service, resources = make_session()
    select(selection, SOURCE, "a,b\n漢字,árbol\n".encode("utf-16-be"), "SYNTHETIC.TAB")
    service.set_draft(SOURCE, replace(MANUAL, encoding=Encoding.UTF16_BE))
    result = service.ingest(SOURCE)
    assert result.status is AttemptStatus.SUCCEEDED
    assert service.get(SOURCE).dataset.values.rows() == [("漢字", "árbol")]

    blob = b"\xff\xfe" + "a,b\nx,\x00\n".encode("utf-16-le")
    select(selection, SOURCE, blob)
    service.set_draft(SOURCE, MANUAL)
    result = service.ingest(SOURCE)
    assert result.status is AttemptStatus.FAILED
    assert result.diagnostic.code == "DECODED_NUL"
    assert service.get(SOURCE).dataset is None
    assert resources.read(OWNER, result.identity.upload_handle) is blob


def test_excel_selection_does_not_invoke_delimited_adapter(workbook_bytes):
    selection, service, _ = make_session()
    selection.submit(SOURCE, SourceFormat.EXCEL, "synthetic.xlsx", workbook_bytes())
    with pytest.raises(IngestionError, match="delimited text"):
        service.ingest(SOURCE)
    assert service.get(SOURCE).dataset is None
