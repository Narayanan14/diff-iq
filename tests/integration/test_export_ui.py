"""R14 integrated Streamlit reporting and artifact lifecycle checks."""

from io import BytesIO
from json import loads
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest
from test_app import APP_PATH, action, widget
from test_results_dashboard import app_with_rows, run

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.duplicates import DeduplicationConfig
from diffiq.domain.normalization import Case, GlobalRules, NormalizationSettings
from diffiq.domain.sources import Side
from diffiq.services.export_service import ExportRejected
from diffiq.services.export_settings import (
    ExportIntent,
    ReportFormat,
    ReportSection,
    ReportType,
    Scope,
    Values,
)
from diffiq.services.investigation_originals import OriginalQuery, OriginalView

SOURCE = b"id,amount\n1,10\n2,20\n3,30\n"
TARGET = b"id,amount\n1,10\n2,21\n3,31\n"


def button(app, name):
    return widget(app.button, name)


def open_export(app):
    app.session_state["workflow_step"] = "Export & Reporting"
    app.run()
    assert not app.exception


def generate(app, setup):
    button(app, "Preview coverage").click().run()
    assert not app.exception and not button(app, "Generate Report").proto.disabled
    button(app, "Generate Report").click().run()
    assert not app.exception
    result = setup.exports.bundle()
    assert result is not None
    return result


def test_export_empty_state_navigation():
    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    open_export(app)
    assert any("No successful reconciliation result" in item.value for item in app.info)
    assert all(item.label != "Generate Report" for item in app.button)
    button(app, "Go to Reconciliation").click().run()
    assert app.session_state["workflow_step"] == "Reconciliation"
    assert not app.exception


def test_all_summary_formats_are_explicitly_generated_and_replace_prior_access():
    app, setup = app_with_rows(SOURCE, TARGET)
    run(app)
    button(app, "Export reconciliation summary").click().run()
    assert not app.exception
    assert app.session_state["workflow_step"] == "Export & Reporting"
    assert app.selectbox(key="r14/type").value is ReportType.SUMMARY
    assert app.selectbox(key="r14/format").value is ReportFormat.EXCEL
    assert app.radio(key="r14/scope").value is Scope.COMPLETE
    assert setup.exports.bundle() is None
    execution = setup.retained_result()
    prior = None
    for fmt in ReportFormat:
        app.selectbox(key="r14/format").select(fmt).run()
        if prior:
            assert setup.exports.bundle().outdated
        assert button(app, "Generate Report").proto.disabled
        bundle = generate(app, setup)
        assert bundle.intent.execution_id == execution.execution_id
        assert bundle.preview.metadata.verdict == execution.summary.acceptance.verdict.value
        assert not bundle.outdated and not app.error
        bodies = [
            setup.exports.download(bundle.generation_id, item.id)[1] for item in bundle.artifacts
        ]
        if fmt is ReportFormat.CSV:
            with ZipFile(BytesIO(bodies[-1])) as archive:
                assert "manifest.json" in archive.namelist()
            assert len(bundle.artifacts) > 2
        elif fmt is ReportFormat.JSON:
            assert loads(bodies[0])["execution"]["execution_id"] == str(execution.execution_id)
        elif fmt is ReportFormat.PDF:
            assert bodies[0].startswith(b"%PDF-")
        elif fmt is ReportFormat.HTML:
            assert b'<script type="application/json"' in bodies[0]
        if prior:
            with pytest.raises(ExportRejected):
                setup.exports.download(prior.generation_id, prior.artifacts[0].id)
        app.run()
        assert setup.exports.bundle() == bundle
        assert setup.exports.download(bundle.generation_id, bundle.artifacts[0].id)[1] == bodies[0]
        prior = bundle


def test_context_preserves_full_filtered_scope_and_resets_after_new_execution():
    app, setup = app_with_rows(SOURCE, TARGET)
    run(app)
    widget(app.multiselect, "Comparison columns").select(setup.retained_result().rules[1][0]).run()
    widget(app.radio, "Values").set_value("Prepared").run()
    button(app, "Export mismatched cells").click().run()
    assert not app.exception
    assert app.radio(key="r14/scope").value is Scope.FILTERED
    assert app.radio(key="r14/values").value is Values.PREPARED
    app.multiselect(key="r14/sections").select(ReportSection.ERRORS).run()
    app.selectbox(key="r14/format").select(ReportFormat.JSON).run()
    bundle = generate(app, setup)
    sections = {item.section: item for item in bundle.preview.sections}
    assert sections[ReportSection.CELLS].entries.selected == 2
    assert not sections[ReportSection.ERRORS].query.search
    assert tuple(section for section, _ in bundle.intent.settings.filters) == (ReportSection.CELLS,)
    app.session_state["workflow_step"] = "Reconciliation"
    app.run()
    open_export(app)
    assert app.radio(key="r14/scope").value is Scope.FILTERED
    assert setup.exports.bundle() == bundle
    app.session_state["workflow_step"] = "Reconciliation"
    app.run()
    run(app)
    open_export(app)
    assert setup.exports.bundle() is None
    assert app.radio(key="r14/scope").value is Scope.COMPLETE
    assert app.selectbox(key="r14/type").value is ReportType.SUMMARY
    with pytest.raises(ExportRejected):
        setup.exports.download(bundle.generation_id, bundle.artifacts[0].id)


def test_invalid_format_settings_preserve_bundle_and_preset_updates():
    app, setup = app_with_rows(SOURCE, TARGET)
    run(app)
    open_export(app)
    bundle = generate(app, setup)
    app.selectbox(key="r14/type").select(ReportType.DETAILED).run()
    app.selectbox(key="r14/format").select(ReportFormat.PDF).run()
    assert app.selectbox(key="r14/type").value is ReportType.DETAILED
    assert any("PDF supports summary sections" in item.value for item in app.warning)
    assert button(app, "Preview coverage").proto.disabled
    assert setup.exports.bundle().outdated
    app.multiselect(key="r14/sections").set_value([ReportSection.SUMMARY]).run()
    assert app.selectbox(key="r14/type").value is ReportType.CUSTOM
    app.text_input(key="r14/filename").set_value("../escape.pdf").run()
    assert button(app, "Preview coverage").proto.disabled
    app.text_input(key="r14/filename").set_value("review.pdf").run()
    assert generate(app, setup).artifacts[0].name == "review.pdf"
    app.selectbox(key="r14/format").select(ReportFormat.CSV).run()
    app.text_input(key="r14/filename").set_value("").run()
    app.checkbox(key="r14/csv/raw").check().run()
    assert button(app, "Preview coverage").proto.disabled
    app.checkbox(key="r14/csv/acknowledge").check().run()
    assert not button(app, "Preview coverage").proto.disabled
    assert bundle.generation_id != setup.exports.bundle().generation_id


def test_stale_settings_and_session_clear_use_the_pinned_success():
    app, setup = app_with_rows(SOURCE, TARGET)
    run(app)
    open_export(app)
    bundle = generate(app, setup)
    setup.stage_normalization(NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    app.run()
    assert any("Stale result" in item.value for item in app.warning)
    button(app, "Preview coverage").click().run()
    assert (
        "The selected result is stale." in app.session_state["export_preview"][1].metadata.warnings
    )
    assert setup.exports.bundle() == bundle
    setup.discard_normalization()
    app.session_state["workflow_step"] = "Data Sources"
    app.run()
    app.file_uploader(key="Source_upload").upload("replacement.csv", SOURCE).run()
    action(app, Side.SOURCE, "Ingest Data")
    open_export(app)
    assert any("Stale result" in item.value for item in app.warning)
    assert any("source.csv" in item.value for item in app.text)
    assert setup.retained_result().execution_id == bundle.intent.execution_id
    app.checkbox(key="confirm_clear_session").check().run()
    button(app, "Clear session data").click().run()
    assert setup.exports.bundle() is None
    with pytest.raises(ExportRejected):
        setup.exports.download(bundle.generation_id, bundle.artifacts[0].id)


def test_keyless_exact_group_handoff_preserves_contributors():
    app, setup = app_with_rows(SOURCE, TARGET)
    setup.set_mode(ComparisonMode.KEYLESS)
    app.run()
    run(app)
    widget(app.selectbox, "Group outcome").select("Exact groups").run()
    button(app, "Export occurrence groups and contributors").click().run()
    assert not app.exception
    bundle = generate(app, setup)
    groups = next(item for item in bundle.preview.sections if item.section is ReportSection.GROUPS)
    assert groups.entries.filtered == 1
    assert groups.contributors.selected == 2
    assert "Mismatched cells" not in app.multiselect(key="r14/sections").options


def test_other_investigation_shortcuts_preserve_their_own_scope():
    app, setup = app_with_rows(SOURCE, TARGET.replace(b"3,31\n", b""))
    run(app)
    for name, action_name, expected in (
        ("Record Analysis", "Export filtered records", ReportSection.MISMATCHES),
        ("Unmatched Records", "Export unmatched records", ReportSection.SOURCE_ONLY),
        ("Data Quality", "Export conversion errors", ReportSection.ERRORS),
        ("Audit & Traceability", "Export rule-based matches", ReportSection.RULE_MATCHES),
    ):
        app.session_state["workflow_step"] = "Reconciliation"
        app.run()
        widget(app.radio, "Investigation section").set_value(name).run()
        button(app, action_name).click().run()
        assert not app.exception
        assert app.session_state["workflow_step"] == "Export & Reporting"
        button(app, "Preview coverage").click().run()
        preview = app.session_state["export_preview"][1]
        assert {part.section for part in preview.sections} == {
            ReportSection.EXECUTION,
            expected,
        }
        assert preview.metadata.settings.scope is Scope.FILTERED
        assert preview.metadata.execution_id == setup.retained_result().execution_id


def test_deduplication_handoff_discloses_and_edits_audit_group_filter():
    app, setup = app_with_rows(SOURCE + b"2,20\n", TARGET)
    setup.set_deduplication(Side.SOURCE, DeduplicationConfig(enabled=True))
    app.run()
    run(app)
    result = setup.retained_result()
    app.session_state["export_handoff"] = ExportIntent.from_investigation(
        result.execution_id,
        ReportFormat.EXCEL,
        ReportSection.DEDUPLICATION,
        OriginalQuery(OriginalView.DEDUPLICATION, side=Side.SOURCE, group_id=0),
        Values.ORIGINAL,
    )
    open_export(app)
    button(app, "Preview coverage").click().run()
    preview = app.session_state["export_preview"][1]
    assert preview.metadata.settings.filters[0][1].group_id == 0
    assert any("Audit group 1" in table.value.to_string() for table in app.dataframe)
    widget(app.checkbox, "Restrict to Source audit group 1").uncheck().run()
    assert button(app, "Generate Report").proto.disabled
    button(app, "Preview coverage").click().run()
    preview = app.session_state["export_preview"][1]
    assert preview.metadata.settings.filters[0][1].group_id is None
