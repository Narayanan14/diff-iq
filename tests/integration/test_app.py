"""R01 Data Sources UI and the foundation smoke test."""

from importlib.metadata import version
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook
from streamlit.testing.v1 import AppTest
from test_excel_ingestion import sheet

from diffiq.domain.comparison import ComparisonMode
from diffiq.domain.duplicates import DuplicateBasis, Retention
from diffiq.domain.normalization import Case, ColumnRules, NumericRules
from diffiq.domain.schema import NameMatching, SchemaPolicy
from diffiq.services.dataset_selection import Side, SourceFormat

APP_PATH = Path(__file__).resolve().parents[2] / "app" / "main.py"


def test_data_sources_screen_displays_identity_privacy_and_status() -> None:
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()

    assert not app.exception
    assert [title.value for title in app.title] == ["DiffIQ"]
    assert [subtitle.value for subtitle in app.subheader] == [
        "Compare. Validate. Reconcile.",
        "Source",
        "Target",
    ]
    assert [caption.value for caption in app.caption] == [f"Version {version('diff-iq')}"]
    assert [widget.label for widget in app.file_uploader] == ["Source file", "Target file"]
    assert "processed on the application server" in app.info[0].value
    assert "trusted local deployment" in app.info[0].value
    assert app.info[-1].value == "No files selected."
    assert not app.button and not app.dataframe


def test_r05_comparison_tab_uses_ingested_schema_without_detailed_profiles():
    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Source_upload").upload(
        "schema.csv", b"value,Value,Extra\n1,text,x\n3,label,y\n"
    ).run()
    app.file_uploader(key="Target_upload").upload("schema.xlsx", excel_bytes([123])).run()
    action(app, Side.SOURCE, "Ingest Data")
    action(app, Side.TARGET, "Ingest Data")
    setup = app.session_state["comparison_setup"]
    assert setup.schema.current().report is None
    app.session_state["workflow_step"] = "Comparison Setup"
    app.run()
    report = setup.schema.current().report
    assert any(item.value == "Source columns: 3 · Target columns: 1" for item in app.text)
    assert any(item.value == "Ambiguous name groups: 1" for item in app.text)
    assert app.radio(key="schema_policy").value is SchemaPolicy.FLEXIBLE
    assert app.radio(key="schema_names").value is NameMatching.INSENSITIVE
    assert report.ambiguous and not report.common
    profiles = app.session_state["dataset_profiling"]
    assert profiles.get(Side.SOURCE).profile is profiles.get(Side.TARGET).profile is None
    app.radio(key="schema_names").set_value(NameMatching.SENSITIVE).run()
    sensitive = setup.schema.current().report
    assert len(sensitive.common) == 1 and not sensitive.ambiguous
    assert any(item.value == "Common-name candidates: 1" for item in app.text)
    assert any("Inferred types differ" in item.value for item in app.warning)
    assert any("Conversion checks are unavailable" in item.value for item in app.text)
    app.radio(key="schema_policy").set_value(SchemaPolicy.STRICT).run()
    assert any("Strict schema policy requires resolution" in item.value for item in app.text)
    strict = setup.schema.current().report
    app.run()
    assert setup.schema.current().report is strict
    app.session_state["workflow_step"] = "Data Sources"
    app.run()
    widget(app.number_input, "Source footer rows to skip").set_value(1).run()
    assert setup.schema.current().report is strict
    action(app, Side.SOURCE, "Apply & Re-ingest")
    assert setup.schema.current().report is None
    app.session_state["workflow_step"] = "Comparison Setup"
    app.run()
    assert setup.schema.current().report.basis.source_version != strict.basis.source_version
    assert not app.exception


def test_upload_replace_clear_and_rerun_through_widgets(workbook_bytes):
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.file_uploader(key="Source_upload").upload("book.xlsx", workbook_bytes(layout="mixed")).run()
    assert app.info[-1].value == "Target file missing."
    app.selectbox(key="Target_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Target_upload").upload("target.tsv", b"A\tB").run()
    assert app.info[-1].value == "Worksheet selection pending."

    service = app.session_state["dataset_selection"]
    source = service.get(Side.SOURCE)
    target = service.get(Side.TARGET)
    ingestion = app.session_state["dataset_ingestion"]
    sheets = app.selectbox(key=f"Source_worksheet_{source.revision}")
    assert sheets.options == [
        "Visible Sheet (visible)",
        "Archive (hidden)",
        "Référence (very hidden)",
    ]
    assert sheets.value is None
    sheets.select("Référence").run()
    assert not app.exception
    assert "Ingest both datasets" in app.info[-1].value
    widget(app.selectbox, "Target delimiter").select("Tab").run()
    assert service.get(Side.SOURCE).worksheet == "Référence"
    app.run()
    assert service.get(Side.SOURCE).revision == source.revision
    assert service.get(Side.TARGET).revision == target.revision

    app.file_uploader(key="Source_upload").set_value(
        ("new.xlsx", workbook_bytes(), "application/octet-stream")
    ).run()
    assert "automatically selected: Visible Sheet" in app.text[1].value
    assert ingestion.get(Side.TARGET).draft.delimiter == "\t"
    app.file_uploader(key="Source_upload").clear().run()
    assert not app.exception and app.info[-1].value == "Source file missing."
    assert service.get(Side.TARGET).ready


def test_errors_are_side_specific_and_do_not_start_downstream_work():
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.file_uploader(key="Source_upload").upload("broken.xlsx", b"synthetic private bytes").run()
    assert not app.exception
    assert "unencrypted .xlsx" in app.error[0].value
    assert "synthetic private bytes" not in app.error[0].value
    assert "invalid selection" in app.warning[-1].value
    assert not app.button and not app.dataframe


def widget(widgets, label):
    return next(item for item in widgets if item.label == label)


def action(app, side, label):
    return (
        next(
            button for button in app.button if button.label == label and button.key.startswith(side)
        )
        .click()
        .run()
    )


def test_excel_delimited_ingest_draft_discard_apply_and_invalidation():
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    source = Side.SOURCE
    target = Side.TARGET
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Source_upload").upload("sample.csv", b"A,B\n1,2\n3,4\n").run()
    app.file_uploader(key="Target_upload").upload("sample.xlsx", excel_bytes(["x"])).run()
    ingest = app.session_state["dataset_ingestion"]
    assert ingest.get(source).attempt is None and ingest.get(target).attempt is None
    app.run()
    assert ingest.get(source).attempt is None and ingest.get(target).attempt is None
    action(app, source, "Ingest Data")
    action(app, target, "Ingest Data")
    initial = ingest.get(source).dataset
    other = ingest.get(target).dataset
    assert initial.values.rows() == [("1", "2"), ("3", "4")]
    assert other is not None and ingest.ready
    assert any("Automatic delimiter ','" in element.value for element in app.text)
    widget(app.number_input, "Source footer rows to skip").set_value(1).run()
    assert ingest.get(source).dataset is initial and not ingest.ready
    action(app, source, "Discard changes")
    assert ingest.ready and ingest.get(source).dataset is initial
    assert widget(app.number_input, "Source footer rows to skip").value == 0
    widget(app.number_input, "Source footer rows to skip").set_value(1).run()
    action(app, source, "Apply & Re-ingest")
    revised = ingest.get(source).dataset
    assert revised.values.rows() == [("1", "2")] and revised.identity != initial.identity
    assert ingest.get(target).dataset is other and ingest.ready
    app.run()
    assert ingest.get(source).dataset is revised
    app.file_uploader(key="Target_upload").clear().run()
    assert ingest.get(target).dataset is None and ingest.get(source).dataset is revised
    assert not ingest.ready and not app.exception


def test_failed_ingestion_retry_and_custom_override_keep_original():
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Source_upload").upload("sample.csv", b"A,B;C\n1,2;3\n").run()
    ingest = app.session_state["dataset_ingestion"]
    action(app, Side.SOURCE, "Ingest Data")
    first = ingest.get(Side.SOURCE).attempt
    assert first.diagnostic.code == "DELIMITER_REVIEW"
    assert any("Choose a delimiter" in entry.value for entry in app.error)
    action(app, Side.SOURCE, "Retry ingestion")
    retry = ingest.get(Side.SOURCE).attempt
    assert retry.identity.upload_handle == first.identity.upload_handle
    assert retry.identity.applied_revision == first.identity.applied_revision
    assert retry.identity.version != first.identity.version
    widget(app.selectbox, "Source delimiter").select("Custom").run()
    widget(app.text_input, "Source custom delimiter").set_value(";").run()
    action(app, Side.SOURCE, "Apply & Re-ingest")
    assert ingest.get(Side.SOURCE).dataset.values.rows() == [("1,2", "3")]
    assert app.dataframe[0].value.iloc[0].tolist() == ["Line 2", "'1,2'", "'3'"]
    widget(app.selectbox, "Source delimiter").select("Comma").run()
    action(app, Side.SOURCE, "Apply & Re-ingest")
    assert app.dataframe[0].value.iloc[0].tolist() == ["Line 2", "'1'", "'2;3'"]
    assert not app.error and not app.exception


def excel_bytes(row):
    workbook = Workbook()
    workbook.active.append(["Value"])
    workbook.active.append(row)
    data = BytesIO()
    workbook.save(data)
    workbook.close()
    return data.getvalue()


def test_excel_cache_diagnostic_and_formula_text_recovery():
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.file_uploader(key="Source_upload").upload("formulas.xlsx", excel_bytes(["=1+2"])).run()
    ingest = app.session_state["dataset_ingestion"]
    action(app, Side.SOURCE, "Ingest Data")
    assert any("Recalculate" in entry.value for entry in app.error)
    assert any("Worksheet Sheet" in entry.value and "Cell A2" in entry.value for entry in app.text)
    widget(app.selectbox, "Source formula mode").select("formula_text").run()
    action(app, Side.SOURCE, "Apply & Re-ingest")
    assert ingest.get(Side.SOURCE).dataset.values.row(0)[0]["text"] == "=1+2"
    assert not app.exception


def test_r03_preview_controls_and_profile_stay_versioned_across_reruns():
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    records = b"A,A\n" + b"".join(f"{i},0\n".encode() for i in range(105)) + b"104,0\n"
    app.file_uploader(key="Source_upload").upload("source.csv", records).run()
    app.file_uploader(key="Target_upload").upload("target.xlsx", excel_bytes(["native"])).run()
    action(app, Side.SOURCE, "Ingest Data")
    action(app, Side.TARGET, "Ingest Data")
    assert not app.exception
    assert any("source.csv · Delimited text" in value.value for value in app.text)
    assert any("target.xlsx · Excel workbook" in value.value for value in app.text)
    assert any(value.value == "Worksheet: Sheet" for value in app.text)
    assert [len(frame.value) for frame in app.dataframe] == [100, 1]
    assert list(app.dataframe[0].value.columns) == ["Original location", "1. A", "2. A"]
    assert app.dataframe[0].value.iloc[-1].tolist() == ["Line 101", "'99'", "'0'"]
    assert app.dataframe[1].value.iloc[0].tolist() == ["Worksheet row 2", "'native'"]
    service = app.session_state["dataset_ingestion"]
    profiling = app.session_state["dataset_profiling"]
    current = service.get(Side.SOURCE).dataset
    target = service.get(Side.TARGET).dataset
    assert profiling.get(Side.SOURCE).profile is profiling.get(Side.TARGET).profile is None

    action(app, Side.SOURCE, "Run detailed profiling")
    profile = profiling.get(Side.SOURCE).profile
    assert profile.duplicate_count == 1
    assert profiling.get(Side.TARGET).profile is None
    assert any(value.value == "Excess duplicate records: 1" for value in app.text)
    widget(app.number_input, "Source preview records").set_value(3).run()
    assert [len(frame.value) for frame in app.dataframe] == [3, 2, 1]
    app.run()
    assert profiling.get(Side.SOURCE).profile is profile
    assert service.get(Side.SOURCE).dataset is current
    assert service.get(Side.TARGET).dataset is target
    action(app, Side.TARGET, "Run detailed profiling")
    target_profile = profiling.get(Side.TARGET).profile
    widget(app.number_input, "Source footer rows to skip").set_value(1).run()
    assert profiling.get(Side.SOURCE).profile is profile
    action(app, Side.SOURCE, "Apply & Re-ingest")
    assert service.get(Side.SOURCE).dataset.row_count == 105
    assert profiling.get(Side.SOURCE).profile is None
    assert profiling.get(Side.TARGET).profile is target_profile
    action(app, Side.SOURCE, "Run detailed profiling")
    assert profiling.get(Side.SOURCE).profile.duplicate_count == 0
    app.file_uploader(key="Source_upload").clear().run()
    assert profiling.get(Side.SOURCE).profile is None
    assert profiling.get(Side.TARGET).profile is target_profile
    assert not app.exception


def test_r03_preview_distinguishes_null_empty_and_literal_or_typed_excel_errors():
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    headers = "".join(
        f'<c r="{letter}1" t="inlineStr"><is><t>{label}</t></is></c>'
        for letter, label in zip("ABCD", ("Error", "Text", "Null", "Empty"), strict=True)
    )
    content = sheet(
        excel_bytes(["original"]),
        f'<row r="1">{headers}</row><row r="2">'
        '<c r="A2" t="e"><v>#DIV/0!</v></c>'
        '<c r="B2" t="inlineStr"><is><t>#DIV/0!</t></is></c>'
        '<c r="D2" t="inlineStr"><is><t></t></is></c></row>',
    )
    app.file_uploader(key="Source_upload").upload("errors.xlsx", content).run()
    widget(app.selectbox, "Source Excel error policy").select("preserve").run()
    action(app, Side.SOURCE, "Ingest Data")
    assert not app.exception
    assert app.dataframe[0].value.iloc[0].tolist() == [
        "Worksheet row 2",
        "Excel error: #DIV/0!",
        "'#DIV/0!'",
        "NULL",
        "''",
    ]
    action(app, Side.SOURCE, "Run detailed profiling")
    assert any(value.value == "Records with Excel errors: 1" for value in app.text)


def test_r03_limit_message_keeps_preview_and_original_dataset(monkeypatch):
    monkeypatch.setenv("DIFFIQ_PROFILE_WORK_BYTES", "1")
    app = AppTest.from_file(str(APP_PATH), default_timeout=10).run()
    app.file_uploader(key="Source_upload").upload("data.xlsx", excel_bytes([123])).run()
    action(app, Side.SOURCE, "Ingest Data")
    ingestion = app.session_state["dataset_ingestion"]
    dataset = ingestion.get(Side.SOURCE).dataset
    action(app, Side.SOURCE, "Run detailed profiling")
    assert any("Exact profiling exceeds the resource limit" in item.value for item in app.error)
    assert app.dataframe[0].value.iloc[0].tolist() == ["Worksheet row 2", "123"]
    assert ingestion.get(Side.SOURCE).dataset is dataset
    assert not app.exception


def test_r04_mode_setup_preserves_data_and_selection_on_rerun():
    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    setup = app.session_state["comparison_setup"]
    radio = app.radio(key="comparison_mode")
    assert radio.value is ComparisonMode.KEY_BASED
    assert radio.options == ["Key-based", "Row position", "Keyless multiset"]
    assert any("Reconciliation keys validation is unavailable" in item.value for item in app.text)
    assert any(item.value == "Comparison readiness: Blocked" for item in app.text)
    radio.set_value(ComparisonMode.ROW_POSITION).run()
    assert setup.settings.mode is ComparisonMode.ROW_POSITION
    assert any("preprocessing can shift" in item.value for item in app.warning)
    assert all("Reconciliation keys validation" not in item.value for item in app.text)
    app.run()
    assert setup.settings.revision == 1
    app.radio(key="comparison_mode").set_value(ComparisonMode.KEYLESS).run()
    assert any("requires null-to-null equality" in item.value for item in app.text)
    assert setup.settings.revision == 2

    app.file_uploader(key="Source_upload").upload("source.xlsx", excel_bytes([1])).run()
    app.file_uploader(key="Target_upload").upload("target.xlsx", excel_bytes([2])).run()
    action(app, Side.SOURCE, "Ingest Data")
    action(app, Side.TARGET, "Ingest Data")
    ingestion = app.session_state["dataset_ingestion"]
    source, target = (ingestion.get(side).dataset for side in Side)
    assert ingestion.ready
    assert any(item.value == "Comparison readiness: Pending" for item in app.text)
    assert all(button.label != "Run reconciliation" for button in app.button)
    app.radio(key="comparison_mode").set_value(ComparisonMode.KEY_BASED).run()
    assert ingestion.get(Side.SOURCE).dataset is source
    assert ingestion.get(Side.TARGET).dataset is target
    app.file_uploader(key="Target_upload").clear().run()
    assert setup.settings.mode is ComparisonMode.KEY_BASED and setup.settings.revision == 3
    assert any(item.value == "Comparison readiness: Blocked" for item in app.text)
    assert not app.exception


def test_r06_r07_setup_uses_native_inputs_and_requires_explicit_recommendation_selection():
    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Source_upload").upload(
        "left.csv", b"Value,Extra\nalpha,x\nbeta,y\n"
    ).run()
    app.file_uploader(key="Target_upload").upload("right.xlsx", excel_bytes(["alpha"])).run()
    action(app, Side.SOURCE, "Ingest Data")
    action(app, Side.TARGET, "Ingest Data")
    app.session_state["workflow_step"] = "Comparison Setup"
    app.run()
    setup = app.session_state["comparison_setup"]
    (pair,) = setup.mapping().suggestions
    assert setup.settings.mapping.mapped == ()
    app.selectbox(key="mapping_suggestion").select(pair).run()
    widget(app.button, "Accept suggested mapping").click().run()
    assert setup.mapping().ordinary_count == 1
    app.radio(key="schema_policy").set_value(SchemaPolicy.STRICT).run()
    (extra,) = setup.mapping().unresolved
    widget(app.selectbox, "Unmatched column").select(extra)
    widget(app.button, "Exclude unmatched column").click().run()
    assert not setup.mapping().unresolved
    widget(app.button, "Find key recommendations").click().run()
    assert setup.settings.key.pairs == ()
    candidate = setup.keys.current(recommend=True).candidates[0]
    widget(app.selectbox, "Recommended key").select(candidate).run()
    widget(app.button, "Apply recommended key").click().run()
    assert setup.settings.key.pairs == (pair,)
    widget(app.button, "Analyze selected original key").click().run()
    data = setup.keys.current().candidates[0].diagnostics
    assert (data.common, data.source_only, data.target_only) == (1, 1, 0)
    assert any("Common distinct keys: 1" in item.value for item in app.text)
    profile = app.session_state["dataset_profiling"]
    assert profile.get(Side.SOURCE).profile is profile.get(Side.TARGET).profile is None
    app.radio(key="comparison_mode").set_value(ComparisonMode.KEYLESS).run()
    assert any("keys are dormant" in item.value for item in app.text)
    assert setup.settings.key.pairs == (pair,)
    assert not app.exception


def test_r08_prospective_preview_and_mode_changes_preserve_original_data():
    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Source_upload").upload("left.csv", b"Group,Note\na,x\na,x\n").run()
    action(app, Side.SOURCE, "Ingest Data")
    app.session_state["workflow_step"] = "Comparison Setup"
    app.run()
    setup = app.session_state["comparison_setup"]
    version = setup.duplicates.choices(Side.SOURCE)[0].version
    prefix = f"duplicate_{Side.SOURCE.value}_{version}"
    assert not app.checkbox(key=f"{prefix}_enabled").value
    app.button(key=f"{prefix}_analyze").click().run()
    assert any("Original exact duplicate groups 1" in item.value for item in app.text)
    app.button(key=f"{prefix}_preview").click().run()
    assert any("Prospective retained 2 · Removed 0" in item.value for item in app.text)
    app.checkbox(key=f"{prefix}_enabled").check().run()
    assert app.button(key=f"{prefix}_preview").disabled
    app.button(key=f"{prefix}_apply").click().run()
    assert setup.duplicates.current_preview(Side.SOURCE) is None
    app.button(key=f"{prefix}_preview").click().run()
    assert any("Prospective retained 1 · Removed 1" in item.value for item in app.text)
    assert len(app.dataframe) > 0
    audit = setup.duplicates.current_preview(Side.SOURCE).audit
    assert audit.dataset.row_count == 2 and audit.retained_ids().to_list() == [2]
    app.radio(key="comparison_mode").set_value(ComparisonMode.ROW_POSITION).run()
    assert any("shift the positions" in item.value for item in app.warning)
    assert setup.duplicates.current_preview(Side.SOURCE).audit is audit
    assert not app.exception


def test_r09_settings_draft_preparation_and_normalized_deduplication():
    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Source_upload").upload(
        "left.csv", b"Group,Rank\n A ,2\na,10\nB,1\n"
    ).run()
    action(app, Side.SOURCE, "Ingest Data")
    app.session_state["workflow_step"] = "Comparison Setup"
    app.run()
    setup = app.session_state["comparison_setup"]
    key, order = setup.duplicates.choices(Side.SOURCE)
    widget(app.checkbox, "Enable deduplication").check().run()
    widget(app.selectbox, "Duplicate basis").select(DuplicateBasis.KEY).run()
    widget(app.multiselect, "Deduplication key columns").set_value([key]).run()
    widget(app.selectbox, "Retention").select(Retention.ORDERED).run()
    widget(app.multiselect, "Ordering columns in precedence order").set_value([order]).run()
    next(item for item in app.selectbox if item.label.startswith("Direction for")).select(
        True
    ).run()
    widget(app.button, "Apply deduplication settings").click().run()
    widget(app.checkbox, "Global trim whitespace").check()
    widget(app.selectbox, "Global case").select(Case.LOWER)
    widget(app.button, "Stage global normalization").click().run()
    assert (
        setup.normalization_draft.defaults.trim and not setup.settings.normalization.defaults.trim
    )
    widget(app.button, "Discard normalization changes").click().run()
    assert not setup.normalization_draft.defaults.trim
    widget(app.checkbox, "Global trim whitespace").check()
    widget(app.selectbox, "Global case").select(Case.LOWER)
    widget(app.button, "Stage global normalization").click().run()
    widget(app.selectbox, "Normalization column").select(order).run()
    widget(app.selectbox, "Conversion type").select("Integer").run()
    widget(app.button, "Stage column normalization").click().run()
    widget(app.button, "Apply normalization changes").click().run()
    widget(app.button, "Preview source normalization").click().run()
    assert setup.duplicates.current_normalization(Side.SOURCE).evidence.failed_cells == 0
    widget(app.button, "Preview deduplication").click().run()
    preview = setup.duplicates.current_preview(Side.SOURCE)
    assert preview.key_collisions == 1 and preview.audit.retained_ids().to_list() == [3, 4]
    assert setup.duplicates.original(Side.SOURCE) is None
    assert not app.exception


def test_r10_rule_editor_applies_and_evaluates_prescribed_cells():
    app = AppTest.from_file(str(APP_PATH), default_timeout=15).run()
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Source_upload").upload("left.csv", b"Value,Aux\n100.004,x\n").run()
    app.file_uploader(key="Target_upload").upload("right.xlsx", excel_bytes([100.013])).run()
    action(app, Side.SOURCE, "Ingest Data")
    action(app, Side.TARGET, "Ingest Data")
    app.session_state["workflow_step"] = "Comparison Setup"
    app.session_state["r10_editor_open"] = True
    app.session_state["r10_probe_open"] = True
    app.run()
    setup = app.session_state["comparison_setup"]
    pair = setup.mapping().suggestions[0]
    app.selectbox(key="mapping_suggestion").select(pair).run()
    widget(app.button, "Accept suggested mapping").click().run()
    setup.stage_normalization(
        setup.normalization_draft.with_column(
            Side.SOURCE, pair.source, ColumnRules(conversion=NumericRules(target="Decimal"))
        )
    )
    setup.apply_normalization()
    app.run()
    widget(app.text_input, "Global absolute tolerance").set_value("-1")
    widget(app.button, "Stage global comparison rules").click().run()
    assert any("nonnegative" in error.value for error in app.error)
    widget(app.text_input, "Global absolute tolerance").set_value("0.009")
    widget(app.text_input, "Global rounding scale").set_value("2")
    widget(app.button, "Stage global comparison rules").click().run()
    assert setup.rule_draft != setup.settings.rules
    widget(app.button, "Discard comparison rules").click().run()
    assert setup.rule_draft == setup.settings.rules
    widget(app.text_input, "Global absolute tolerance").set_value("0.009")
    widget(app.text_input, "Global rounding scale").set_value("2")
    widget(app.button, "Stage global comparison rules").click().run()
    widget(app.button, "Apply comparison rules").click().run()
    widget(app.button, "Evaluate cells").click().run()
    assert any(item.value == "TOLERANCE_MATCH" for item in app.text)
    app.radio(key="comparison_mode").set_value(ComparisonMode.KEYLESS).run()
    assert any("Keyless mode requires global null equality" in item.value for item in app.warning)
    assert not app.exception


def test_r11_setup_shows_blocker_for_excluded_incompatible_key():
    from datetime import date

    from diffiq.domain.keys import InvalidKeyPolicy

    app = AppTest.from_file(APP_PATH, default_timeout=15).run()
    app.selectbox(key="Source_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Source_upload").upload("source.csv", b"value,day\n1,2026-01-01\n").run()
    workbook = Workbook()
    workbook.active.append(("value", "day"))
    workbook.active.append((1, date(2026, 1, 1)))
    stream = BytesIO()
    workbook.save(stream)
    app.file_uploader(key="Target_upload").upload("target.xlsx", stream.getvalue()).run()
    action(app, Side.SOURCE, "Ingest Data")
    action(app, Side.TARGET, "Ingest Data")
    app.session_state["workflow_step"] = "Comparison Setup"
    app.run()
    app.radio(key="schema_policy").set_value(SchemaPolicy.STRICT).run()
    setup = app.session_state["comparison_setup"]
    value, day = setup.mapping().suggestions
    setup.save_mapping(value)
    setup.save_mapping(day, compare=False)
    setup.set_keys((day,), invalid_policy=InvalidKeyPolicy.EXCLUDE)
    app.run()
    assert not app.exception
    assert any("day / day requires compatible" in item.value for item in app.text)
