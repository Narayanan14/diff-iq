"""Exercise the actual R12 Streamlit review controls and stored dashboard."""

from decimal import Decimal
from json import loads

import pytest
from streamlit.testing.v1 import AppTest
from test_app import APP_PATH, action, widget
from test_paired_matching import decimal_columns
from test_reconciliation_preparation import apply_normalization

from diffiq.domain.acceptance import Verdict
from diffiq.domain.acceptance_config import AcceptanceMode
from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.duplicates import (
    DeduplicationConfig,
    PreparationErrorPolicy,
    ResidualDuplicatePolicy,
)
from diffiq.domain.keys import InvalidKeyPolicy
from diffiq.domain.normalization import Case, GlobalRules, NormalizationSettings
from diffiq.domain.sources import Side, SourceFormat
from diffiq.services import comparison_setup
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


def choose_row(app, column, index):
    (grid,) = [
        frame
        for frame in app.dataframe
        if frame.key and "/grid-" in frame.key and column in frame.value.columns
    ]
    app.session_state[grid.key] = {"selection": {"rows": [index], "columns": [], "cells": []}}
    app.run()
    assert not app.exception
    return grid.key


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
    assert widget(app.radio, "Investigation section").value == "Column Analysis"
    assert widget(app.radio, "Values").value == "Original"
    choose_row(app, "Source value", 0)
    assert any("Selected cell · Source row 3 · Target row 3" in item.value for item in app.text)
    widget(app.radio, "Investigation section").set_value("Record Analysis").run()
    choose_row(app, "Columns with differences", 0)
    assert not app.exception
    assert any("1 mismatched columns" in text.value for text in app.caption)
    assert widget(app.selectbox, "Cells per page").value == 10
    assert widget(app.selectbox, "Comparison details").value == "Mismatched columns"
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
    assert widget(app.radio, "Investigation section").value == "Column Analysis"
    assert widget(app.multiselect, "Comparison columns").value == [column_intent.column]
    widget(app.selectbox, "Summary investigation scope").select(0).run()
    assert app.session_state["result_investigation_intent"].scope is InvestigationScope.COMPARISON
    assert widget(app.radio, "Investigation section").value == "Record Analysis"
    assert widget(app.selectbox, "Record outcome").value == "All paired records"
    widget(app.selectbox, "Outcome chart investigation scope").select(4).run()
    assert app.session_state["result_investigation_intent"].scope is InvestigationScope.MISMATCH
    assert widget(app.selectbox, "Record outcome").value == "Mismatched records"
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
    assert any("No comparison columns have ordinary mismatches" in item.value for item in app.info)
    setup.set_mode(ComparisonMode.KEYLESS)
    app.run()
    run(app)
    result = setup.retained_result()
    assert any("inapplicable in keyless mode" in item.value for item in app.caption)
    assert widget(app.radio, "Investigation section").value == "Group Analysis"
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
    assert any("Showing 1–1 of 1 mismatched cells" in item.value for item in app.caption)
    assert setup.retained_result() == before and not app.exception


def test_keyed_sections_keep_business_scope_and_fence_duplicate_pair_selection():
    header = b"customer,region,gender,country,amount\n"
    source = header + (
        b" ACME ,E,Female,GB,1\nacme,e,Female,DE,2\nB,e,B,BE,1\n"
        b"B,e,B,BE,1\n,e,invalid,GB,bad\nLEFT,e,L,GB,1\nD,e,D,GB,bad\n"
    )
    target = header + (
        b"acme,e,Female,GB,1\nACME,E,Male,FR,2\nB,e,B,BE,1\nRIGHT,e,R,GB,1\nD,e,D,GB,3\n"
    )
    app, setup = app_with_rows(source, target)
    setup.set_mode(ComparisonMode.KEY_BASED)
    customer, region, gender, country, amount = setup.mapping().suggestions
    for key in (customer, region):
        setup.save_mapping(key, replacing=key, compare=False)
    setup.set_keys((customer, region), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    setup.set_residual_duplicate_policy(ResidualDuplicatePolicy.IDENTICAL_FIRST)
    setup.set_deduplication(Side.SOURCE, DeduplicationConfig(enabled=True))
    setup.set_preparation_error_policy(PreparationErrorPolicy.CONTINUE)
    decimal_columns(
        setup, (amount,), NormalizationSettings(defaults=GlobalRules(case=Case.LOWER, trim=True))
    )
    app.run()
    run(app)
    before = setup.retained_result()
    assert (
        before.counts.exact_matches,
        before.counts.mismatch_pairs,
        before.counts.conversion_error_pairs,
    ) == (2, 1, 1)
    assert before.summary.records.overall_unmatched_rate.numerator == 2
    assert before.summary.records.overall_unmatched_rate.denominator == 6
    scope_filter = widget(app.multiselect, "Comparison columns")
    scope_filter.set_value([gender, country]).run()
    widget(app.text_input, "Search by key or original row").set_value("acme").run()
    assert any("Showing 1–2 of 2 mismatched cells" in item.value for item in app.caption)
    widget(app.radio, "Values").set_value("Both").run()
    frame = next(
        item.value for item in app.dataframe if "Source value prepared" in item.value.columns
    )
    assert frame["Comparison column"].to_list() == ["gender", "country"]
    assert frame["customer prepared"].to_list() == ["acme", "acme"]
    widget(app.radio, "Values").set_value("Prepared").run()
    prepared = next(item.value for item in app.dataframe if "Source value" in item.value.columns)
    assert prepared["Source value"].to_list() == ["female", "de"]
    widget(app.radio, "Investigation section").set_value("Record Analysis").run()
    widget(app.selectbox, "Record outcome").select("All paired records").run()
    widget(app.text_input, "Search by key or original row").set_value("acme").run()
    selected_key = choose_row(app, "Columns with differences", 0)
    assert any("Source row 2" in item.value for item in app.text)
    choose_row(app, "Columns with differences", 1)
    assert any("Source row 3" in item.value for item in app.text)
    assert widget(app.selectbox, "Comparison details").value == "Mismatched columns"
    widget(app.radio, "Investigation section").set_value("Column Analysis").run()
    assert widget(app.text_input, "Search by key or original row").value == "acme"
    assert widget(app.multiselect, "Comparison columns").value == [gender, country]

    quality = widget(app.selectbox, "Data quality investigation scope")
    quality.select(0).run()
    assert widget(app.radio, "Investigation section").value == "Data Quality"
    assert any("1 invalid-key records" in item.value for item in app.caption)
    quality = widget(app.selectbox, "Data quality investigation scope")
    quality.select(1).run()
    assert any("1 duplicate key groups" in item.value for item in app.caption)
    widget(app.selectbox, "Data quality investigation scope").select(2).run()
    assert any("2 conversion diagnostic occurrences" in item.value for item in app.caption)
    assert any("2 distinct affected originals" in item.value for item in app.caption)
    widget(app.selectbox, "Data quality investigation scope").select(3).run()
    assert widget(app.radio, "Investigation section").value == "Audit & Traceability"
    assert any("deduplication audit originals" in item.value for item in app.caption)
    widget(app.selectbox, "Outcome chart investigation scope").select(2).run()
    choose_row(app, "Dataset side", 0)
    assert widget(app.radio, "Investigation section").value == "Unmatched Records"
    assert any("Selected original" in item.value for item in app.markdown)
    assert widget(app.multiselect, "Visible columns").value == []
    widget(app.selectbox, "Outcome chart investigation scope").select(3).run()
    grid = next(
        item.value for item in app.dataframe if item.key and "Target Only/grid-" in item.key
    )
    assert grid["Dataset side"].to_list() == ["Target"]
    assert setup.retained_result() == before

    run(app)
    assert setup.retained_result().execution_id != before.execution_id
    assert widget(app.radio, "Investigation section").value == "Column Analysis"
    assert widget(app.text_input, "Search by key or original row").value == ""
    assert not any(frame.key == selected_key for frame in app.dataframe)


def test_keyless_group_selection_shows_contributors_without_positional_pairs():
    app, setup = app_with_rows(
        b"v,g\nAPPLE,x\napple,x\npear,x\n", b"v,g\napple,x\nApple,x\nberry,x\n"
    )
    setup.set_mode(ComparisonMode.KEYLESS)
    apply_normalization(setup, NormalizationSettings(defaults=GlobalRules(case=Case.LOWER)))
    app.run()
    run(app)
    assert widget(app.radio, "Investigation section").value == "Group Analysis"
    assert "Column Analysis" not in widget(app.radio, "Investigation section").options
    assert any("Column Analysis is unavailable" in item.value for item in app.caption)
    groups = next(item.value for item in app.dataframe if item.key and "/grid-" in item.key)
    assert groups["Matches with rules"].sum() == 1
    match_index = groups.index[groups["Matches with rules"] == 1][0]
    choose_row(app, "Matches with rules", int(match_index))
    assert any("Showing 1–4 of 4 contributing originals" in item.value for item in app.caption)
    assert not any(
        "Working position" in item.value.columns
        for item in app.dataframe
        if item.key and "/grid-" in item.key
    )
    widget(app.selectbox, "Outcome chart investigation scope").select(1).run()
    assert widget(app.radio, "Investigation section").value == "Audit & Traceability"
    assert any("Showing 1–1 of 1 occurrence groups" in item.value for item in app.caption)
