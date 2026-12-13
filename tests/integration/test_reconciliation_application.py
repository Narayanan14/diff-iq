"""R11 publication, retention, explicit application execution, and isolation."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from io import BytesIO
from threading import Event

import pytest
from openpyxl import Workbook
from streamlit.testing.v1 import AppTest
from test_app import APP_PATH, action, widget
from test_comparison_setup import _ingest
from test_headless_reconciliation import configure_mode
from test_paired_matching import decimal_columns
from test_reconciliation_preparation import csv_pair

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.comparison_rules import RuleSettings
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    DuplicateBasis,
    OrderColumn,
    PreparationErrorPolicy,
    Retention,
)
from diffiq.domain.execution import ExecutionFailure, ExecutionStage
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.normalization import (
    Case,
    ColumnRules,
    GlobalRules,
    NormalizationSettings,
    NumericRules,
)
from diffiq.domain.normalization_prepare import NormalizationLimits
from diffiq.domain.reconciliation import ReconciliationStatus
from diffiq.domain.sources import Side, SourceFormat
from diffiq.services import comparison_setup
from diffiq.services.investigation_queries import Category, InvestigationQuery, ResultScope

SOURCE = b"code,value\na,RED\nb,blue\nc,green\n"


def execute(setup, on_stage=None):
    return setup.execute_reconciliation(setup.review_execution().basis, on_stage)


def configured():
    setup = csv_pair(b"k,v\na,x\n", b"k,v\na,y\n")
    configure_mode(setup, ComparisonMode.KEY_BASED)
    return setup


def test_publication_replaces_only_on_complete_success_and_fences_old_id(monkeypatch):
    setup = configured()
    stages = []
    assert setup.retained_result() is None
    first = execute(setup, stages.append)
    assert first.status is ReconciliationStatus.SUCCESS
    assert stages == [
        ExecutionStage.PREPARATION,
        ExecutionStage.MATCHING,
        ExecutionStage.PUBLICATION,
    ]
    previous = setup.retained_result()
    assert previous.current and previous.counts.mismatch_pairs == 1
    saved_build = comparison_setup.build_result

    def incomplete(*args):
        result = saved_build(*args)
        return replace(result, _source_records=result.source_records.head(0))

    with monkeypatch.context() as patch:
        patch.setattr(comparison_setup, "build_result", incomplete)
        failed = execute(
            setup,
            lambda stage: (
                setup.retained_result() == previous
                or pytest.fail("A partial result became visible.")
            ),
        )
    assert failed.status is ExecutionFailure.FAILED
    assert failed.diagnostics[0].code == "RESULT_INCOMPLETE"
    assert setup.retained_result() == previous
    second = execute(setup)
    assert second.status is ReconciliationStatus.SUCCESS
    assert second.attempt_id != first.attempt_id
    with pytest.raises(ValueError, match="unavailable"):
        setup.result_evidence(first.attempt_id, "source_records")


def test_busy_command_guard_and_previous_result_on_technical_failure(monkeypatch):
    setup = configured()
    first = execute(setup)
    scope = ResultScope(first.attempt_id, InvestigationQuery(Category.ALL))
    initial = setup.investigate(scope)
    entered, release = Event(), Event()

    def fail(*args):
        entered.set()
        assert release.wait(10)
        raise RuntimeError("private payload")

    monkeypatch.setattr(comparison_setup, "build_result", fail)
    with ThreadPoolExecutor() as pool:
        future = pool.submit(execute, setup)
        try:
            assert entered.wait(10)
            active = setup.execution_state
            assert active.stage is ExecutionStage.MATCHING and active.status is None
            duplicate = execute(setup)
            assert duplicate.diagnostics[0].code == "EXECUTION_ACTIVE"
            assert setup.execution_state == active
            assert setup.retained_result().execution_id == first.attempt_id
            assert not setup.clear_session(confirmed=False)
            for command in (
                lambda: setup.clear_session(confirmed=True),
                lambda: setup.set_mode(ComparisonMode.KEYLESS),
                lambda: setup.stage_rules(RuleSettings()),
                lambda: setup._selection.remove(Side.TARGET),
                lambda: setup._ingestion.discard_draft(Side.SOURCE),
            ):
                with pytest.raises(ValueError, match="active"):
                    command()
        finally:
            release.set()
        failure = future.result(10)
    assert failure.status is ExecutionFailure.FAILED
    assert "private payload" not in failure.diagnostics[0].message
    assert not setup.execution_active and setup.retained_result().execution_id == first.attempt_id
    assert setup.investigate(scope) == initial
    assert setup.clear_session(confirmed=True)
    assert setup.retained_result() is None and setup.execution_state is None
    assert setup._selection._resources.size_bytes == 0


def test_fence_catches_superseded_result_after_integrity_check(monkeypatch):
    setup = configured()
    first = execute(setup)
    check = comparison_setup.checked_result_size

    def supersede(result, plan):
        size = check(result, plan)
        # Inject a revision change at the publication boundary, bypassing guarded commands.
        with setup._selection.locked():
            setup._settings = replace(setup.settings, revision=setup.settings.revision + 1)
        return size

    monkeypatch.setattr(comparison_setup, "checked_result_size", supersede)
    failure = execute(setup)
    assert failure.status is ExecutionFailure.FAILED
    assert failure.diagnostics[0].code == "STALE_EXECUTION"
    assert setup.retained_result().execution_id == first.attempt_id


def test_drafts_and_reingestion_preserve_retained_original_lineage_and_isolate_sessions():
    setup = configured()
    submit = execute(setup)
    previous = setup.retained_result()
    prior_page = setup.result_evidence(submit.attempt_id, "source_records", limit=1)
    assert prior_page.total == 1 and "line_start" in prior_page.columns
    assert prior_page.rows[0][prior_page.columns.index("line_start")] == 2
    other = configured()
    with pytest.raises(ValueError, match="unavailable"):
        other.result_evidence(submit.attempt_id, "source_records")
    with pytest.raises(ValueError, match="100"):
        setup.result_evidence(submit.attempt_id, "source_records", limit=101)

    old_basis = setup.review_execution().basis
    ingest = setup._ingestion
    draft = replace(ingest.get(Side.SOURCE).draft, footer_rows=1)
    ingest.set_draft(Side.SOURCE, draft)
    assert setup.retained_result().current
    assert execute(setup).status is ExecutionFailure.VALIDATION_FAILED
    assert setup.retained_result() == previous

    reapplied = ingest.apply_and_reingest(Side.SOURCE)
    assert reapplied.identity.version != previous.source.version
    assert not setup.retained_result().current
    assert setup.result_evidence(submit.attempt_id, "source_records", limit=1) == prior_page

    _ingest(setup._selection, ingest, Side.SOURCE, b"k,v\nb,z\nc,w\n")
    assert not setup.retained_result().current
    assert setup.retained_result().source == previous.source
    assert setup.result_evidence(submit.attempt_id, "source_records", limit=1) == prior_page
    assert setup.execute_reconciliation(old_basis).diagnostics[0].code == "STALE_SETUP"
    setup.schema.refresh()
    assert execute(setup).status is ExecutionFailure.VALIDATION_FAILED
    assert not setup.retained_result().current


def test_retention_pressure_emits_eviction_and_execution_can_continue():
    setup = configured()
    first = execute(setup)
    admitted = setup.admit_execution().plan
    assert admitted is not None and setup._result_bytes > 0
    setup.release_execution(admitted)
    setup._probe_limits = NormalizationLimits(
        work_bytes=admitted.estimated_work_bytes + setup._result_bytes - 1
    )
    second = execute(setup)
    assert second.status is ReconciliationStatus.SUCCESS
    assert setup.evicted_result == first.attempt_id
    assert setup.retained_result().execution_id == second.attempt_id
    with pytest.raises(ValueError, match="unavailable"):
        setup.result_evidence(first.attempt_id, "source_records")
    with pytest.raises(ValueError, match="unavailable"):
        setup.investigate(ResultScope(first.attempt_id, InvestigationQuery(Category.ALL)))


@pytest.mark.parametrize("mode", list(ComparisonMode))
def test_app_executes_csv_and_xlsx_once_and_reads_stored_mode_evidence(mode, monkeypatch):
    app = AppTest.from_file(str(APP_PATH), default_timeout=20).run()
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Source_upload").upload("source.csv", SOURCE).run()
    workbook = Workbook()
    workbook.active.append(("code", "value"))
    for row in (("a", "red"), ("b", "brown"), ("d", "green")):
        workbook.active.append(row)
    output = BytesIO()
    workbook.save(output)
    app.file_uploader(key="Target_upload").upload("target.xlsx", output.getvalue()).run()
    action(app, Side.SOURCE, "Ingest Data")
    action(app, Side.TARGET, "Ingest Data")
    setup = app.session_state["comparison_setup"]
    setup.set_mode(mode)
    setup.schema.refresh()
    code, value = setup.mapping().suggestions
    setup.save_mapping(code, compare=False)
    setup.save_mapping(value)
    if mode is ComparisonMode.KEY_BASED:
        setup.set_keys((code,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.stage_normalization(NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    setup.apply_normalization()

    app.session_state["workflow_step"] = "Reconciliation"
    app.run()
    assert setup.retained_result() is None
    widget(app.button, "Execute Reconciliation").click().run()
    assert not app.exception
    result = setup.retained_result()
    assert result is not None and result.counts.rule_matches == 1
    expected = {
        ComparisonMode.KEY_BASED: (0, 1, 1, 2, 1),
        ComparisonMode.ROW_POSITION: (1, 0, 0, 3, 1),
        ComparisonMode.KEYLESS: (1, 1, 1, None, None),
    }[mode]
    counts = result.counts
    assert (
        counts.exact_matches,
        counts.source_only,
        counts.target_only,
        counts.compared_pairs,
        counts.mismatch_pairs,
    ) == expected
    assert any("Authoritative result" == header.value for header in app.subheader)

    def unexpected(*args):
        pytest.fail("Result viewing invoked matching.")

    monkeypatch.setattr(comparison_setup, "build_result", unexpected)
    app.session_state["workflow_step"] = "Comparison Setup"
    app.run()
    app.session_state["workflow_step"] = "Reconciliation"
    app.run()
    assert setup.retained_result() == result
    worksheet = setup.result_evidence(result.execution_id, "target_records", limit=1)
    assert worksheet.rows[0][worksheet.columns.index("worksheet_row")] == 2
    if mode is ComparisonMode.KEYLESS:
        assert setup.result_evidence(result.execution_id, "groups", limit=1).total == 4
        with pytest.raises(ValueError, match="unavailable"):
            setup.result_evidence(result.execution_id, "cells")
    if mode is ComparisonMode.ROW_POSITION:
        widget(app.checkbox, "Confirm clearing this session").check().run()
        widget(app.button, "Clear session data").click().run()
        assert not app.exception and setup.retained_result() is None
        for side in Side:
            assert app.file_uploader(key=f"{side}_upload_workspace_1").value is None


def test_published_four_position_conversion_keeps_later_pairs_and_strict_retry_preserves_result():
    setup = csv_pair(b"v\n10\nwrong\n30\n40\n", b"v\n10\n20\n30\n40\n")
    setup.set_mode(ComparisonMode.ROW_POSITION)
    decimal_columns(setup, setup.mapping().suggestions)
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    published = execute(setup)
    assert published.status is ReconciliationStatus.SUCCESS_WITH_WARNINGS
    pairs = setup.result_evidence(published.attempt_id, "pairs")
    outcomes = [row[pairs.columns.index("outcome")] for row in pairs.rows]
    assert outcomes == ["EXACT_MATCH", "CONVERSION_ERROR", "EXACT_MATCH", "EXACT_MATCH"]
    setup.set_preparation_error_policy(PreparationErrorPolicy.STRICT)
    blocked = execute(setup)
    assert blocked.status is ExecutionFailure.VALIDATION_FAILED
    assert setup.retained_result().execution_id == published.attempt_id
    assert not setup.retained_result().current


def test_resource_rejection_preserves_success_and_header_only_run_publishes():
    setup = csv_pair(b"k,v\n", b"k,v\na,y\n")
    setup.set_mode(ComparisonMode.KEYLESS)
    first = execute(setup)
    assert first.status is ReconciliationStatus.SUCCESS_WITH_WARNINGS
    result = setup.retained_result()
    assert result.counts.target_only == 1 and result.counts.compared_pairs is None
    setup._probe_limits = NormalizationLimits(component_cells=1)
    blocked = execute(setup)
    assert blocked.status is ExecutionFailure.VALIDATION_FAILED
    assert blocked.diagnostics[0].code == "EXECUTION_LIMIT"
    assert setup.retained_result() == result and setup.evicted_result is None


def test_unresolved_deduplication_is_audited_separately_from_exact_matches():
    rows = b"k,slot,rank,v\na,x,10,1\nb,bad,3,2\nc,1,broken,3\nd,1,9,4\n"
    setup = csv_pair(rows, rows)
    key, slot, rank, _ = setup.mapping().suggestions
    for pair in (key, slot, rank):
        setup.save_mapping(pair, replacing=pair, compare=False)
    setup.set_keys((key,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    normalization = NormalizationSettings()
    for binding in (slot.source, rank.source):
        normalization = normalization.with_column(
            Side.SOURCE, binding, ColumnRules(conversion=NumericRules(target="Integer"))
        )
    setup.stage_normalization(normalization)
    setup.apply_normalization()
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    setup.set_deduplication(
        Side.SOURCE,
        DeduplicationConfig(
            enabled=True,
            basis=DuplicateBasis.KEY,
            key=(slot.source,),
            retention=Retention.ORDERED,
            order=(OrderColumn(rank.source),),
        ),
    )
    published = execute(setup)
    assert published.status is ReconciliationStatus.SUCCESS_WITH_WARNINGS
    result = setup.retained_result()
    assert result.counts.exact_matches == 4
    assert result.counts.source.deduplicated == result.counts.source.quality_excluded == 0
    page = setup.result_evidence(result.execution_id, "source_deduplication")
    reasons = [row[page.columns.index("reason")] for row in page.rows]
    assert reasons == [
        "CONVERSION_ERROR",
        "CONVERSION_ERROR",
        "ORDERING_ERROR_GROUP",
        "ORDERING_ERROR_GROUP",
    ]
    assert "DEDUPLICATION_ISSUES" in {item.code for item in result.diagnostics}
