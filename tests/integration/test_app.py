"""R01 Data Sources UI and the foundation smoke test."""

from importlib.metadata import version
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook
from streamlit.testing.v1 import AppTest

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
