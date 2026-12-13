"""Exercise the actual R12 Streamlit review controls and stored dashboard."""

from decimal import Decimal
from json import loads

import pytest
from streamlit.testing.v1 import AppTest
from test_app import APP_PATH, action, widget

from diffiq.domain.acceptance import Verdict
from diffiq.domain.acceptance_config import AcceptanceMode
from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.sources import Side, SourceFormat
from diffiq.services import comparison_setup
from diffiq.services.investigation_queries import Category
from diffiq.services.reconciliation_results import InvestigationScope


def app_with_rows(source, target):
    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Source_upload").upload("source.csv", source).run()
    app.selectbox(key="Target_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Target_upload").upload("target.csv", target).run()
    if source == b"v\n":
        widget(app.selectbox, "Source delimiter").select("Single column").run()
    if target == b"v\n":
        widget(app.selectbox, "Target delimiter").select("Single column").run()
    action(app, Side.SOURCE, "Ingest Data")
    action(app, Side.TARGET, "Ingest Data")
    setup = app.session_state["comparison_setup"]
    setup.set_mode(ComparisonMode.ROW_POSITION)
    setup.schema.refresh()
    for pair in setup.mapping().suggestions:
        setup.save_mapping(pair)
    app.session_state["workflow_step"] = "Reconciliation"
    app.run()
    return app, setup


def run(app):
    widget(app.button, "Execute Reconciliation").click().run()
    assert not app.exception


def test_acceptance_controls_validation_and_dashboard_navigation_are_result_scoped(monkeypatch):
    app, setup = app_with_rows(b"v\na\nb\n", b"v\na\ny\n")
    widget(app.selectbox, "Acceptance mode").select(AcceptanceMode.CONFIGURABLE).run()
    minimum = "Minimum overall match percentage"
    widget(app.text_input, minimum).set_value("invalid").run()
    assert widget(app.button, "Execute Reconciliation").disabled
    assert widget(app.button, "Apply acceptance settings").disabled
    widget(app.text_input, minimum).set_value("50").run()
    widget(app.text_input, "Maximum mismatched pairs").set_value("1").run()
    widget(app.button, "Apply acceptance settings").click().run()
    run(app)
    before = setup.retained_result()
    assert before.summary.acceptance.verdict is Verdict.PASS
    assert before.settings.acceptance.minimum_overall == Decimal(50)
    assert widget(app.metric, "Overall match rate").value == "50.00%"
    assert widget(app.selectbox, "Investigation category").value is Category.MISMATCH
    assert widget(app.radio, "Values").value == "Original"
    widget(app.selectbox, "Inspect entry").select(0).run()
    assert not app.exception
    assert any("1 mismatched columns" in text.value for text in app.text)
    assert widget(app.selectbox, "Cells per page").value == 10
    widget(app.checkbox, "Mismatched columns only").check().run()
    widget(app.radio, "Values").set_value("Both").run()
    assert not app.exception
    assert {name.value for name in app.subheader} >= {
        "Execution overview",
        "Reconciliation summary",
        "Record outcome distribution",
        "Schema comparison summary",
        "Column comparison statistics",
        "Data quality and preprocessing",
    }
    donut, ranking, side_accountability = app.get("plotly_chart")
    donut_series = loads(donut.proto.spec)["data"][0]
    assert donut_series["hole"] > 0
    assert donut_series["texttemplate"] == ["%{percent}", "", "", "", "%{percent}", ""]
    assert dict(zip(donut_series["labels"], donut_series["values"], strict=True)) == {
        "Exact matches": 1,
        "Matches with rules": 0,
        "Source only": 0,
        "Target only": 0,
        "Mismatched pairs": 1,
        "Conversion-error pairs": 0,
    }
    assert loads(ranking.proto.spec)["data"][0]["x"] == [1]
    assert [
        sum(trace["y"][index] for trace in loads(side_accountability.proto.spec)["data"])
        for index in (0, 1)
    ] == [2, 2]

    def fail_if_recomputed(*_):
        pytest.fail("Dashboard interactions must never rebuild the authoritative result.")

    monkeypatch.setattr(comparison_setup, "build_result", fail_if_recomputed)
    widget(app.selectbox, "Column table investigation scope").select(0).run()
    column_intent = app.session_state["result_investigation_intent"]
    assert column_intent.scope is InvestigationScope.COLUMN
    assert column_intent.execution_id == before.execution_id
    assert widget(app.selectbox, "Investigation category").value is Category.COLUMN
    assert widget(app.checkbox, "Require a mismatch on this column").value
    widget(app.selectbox, "Summary investigation scope").select(0).run()
    assert app.session_state["result_investigation_intent"].scope is InvestigationScope.COMPARISON
    assert widget(app.selectbox, "Investigation category").value is Category.ALL
    widget(app.selectbox, "Outcome chart investigation scope").select(4).run()
    assert app.session_state["result_investigation_intent"].scope is InvestigationScope.MISMATCH
    assert setup.retained_result() == before
    widget(app.text_input, minimum).set_value("75").run()
    assert setup.retained_result().current and widget(app.button, "Execute Reconciliation").disabled
    widget(app.button, "Apply acceptance settings").click().run()
    assert not setup.retained_result().current
    assert setup.retained_result().summary.acceptance.verdict is Verdict.PASS
    assert any("Retained result is stale" in item.value for item in app.warning)
    assert any("Investigation uses the pinned execution" in item.value for item in app.warning)


def test_dashboard_presents_empty_eligible_and_keyless_without_fabricated_pair_metrics():
    app, setup = app_with_rows(b"v\n", b"v\n")
    widget(app.selectbox, "Acceptance mode").select(AcceptanceMode.STRICT).run()
    widget(app.button, "Apply acceptance settings").click().run()
    run(app)
    assert setup.retained_result().summary.acceptance.verdict is Verdict.FAIL
    assert widget(app.metric, "Overall match rate").value.startswith("N/A")
    assert any("no evaluated pairs" in item.value for item in app.caption)
    setup.set_mode(ComparisonMode.KEYLESS)
    app.run()
    run(app)
    result = setup.retained_result()
    assert any("inapplicable in keyless mode" in item.value for item in app.caption)
    assert not any(item.label == "Column table investigation scope" for item in app.selectbox)
    with pytest.raises(ValueError, match="inapplicable"):
        setup.investigation_intent(result.execution_id, InvestigationScope.MISMATCH)


def test_investigation_page_resets_when_original_search_changes():
    rows = b"v,x\n" + b"same,source\n" * 28
    target = b"v,x\n" + b"same,target\n" * 28
    app, setup = app_with_rows(rows, target)
    run(app)
    before = setup.retained_result()
    widget(app.number_input, "Page").set_value(2).run()
    assert widget(app.number_input, "Page").value == 2
    widget(app.text_input, "Search by original row or record reference").set_value("29").run()
    assert widget(app.number_input, "Page").value == 1
    assert any("1 entries in this view" in item.value for item in app.caption)
    assert setup.retained_result() == before and not app.exception
