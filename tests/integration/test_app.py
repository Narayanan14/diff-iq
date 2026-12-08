"""R01 Data Sources UI and the foundation smoke test."""

from importlib.metadata import version
from pathlib import Path

from streamlit.testing.v1 import AppTest

from diffiq.services.dataset_selection import Side, SourceFormat

APP_PATH = Path(__file__).resolve().parents[2] / "app" / "main.py"


def test_data_sources_screen_displays_identity_privacy_and_status() -> None:
    app = AppTest.from_file(str(APP_PATH)).run()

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
    app = AppTest.from_file(str(APP_PATH)).run()
    app.file_uploader(key="Source_upload").upload("book.xlsx", workbook_bytes(layout="mixed")).run()
    assert app.info[-1].value == "Target file missing."
    app.selectbox(key="Target_type").select(SourceFormat.DELIMITED).run()
    app.file_uploader(key="Target_upload").upload("target.tsv", b"A\tB").run()
    assert app.info[-1].value == "Worksheet selection pending."

    service = app.session_state["dataset_selection"]
    source = service.get(Side.SOURCE)
    target = service.get(Side.TARGET)
    sheets = app.selectbox(key=f"Source_worksheet_{source.revision}")
    assert sheets.options == [
        "Visible Sheet (visible)",
        "Archive (hidden)",
        "Référence (very hidden)",
    ]
    assert sheets.value is None
    sheets.select("Référence").run()
    assert not app.exception
    assert "Ingestion controls are not yet available" in app.success[-1].value
    app.selectbox(key=f"Target_delimiter_{target.revision}").select("Tab").run()
    assert service.get(Side.SOURCE).worksheet == "Référence"
    app.run()
    assert service.get(Side.SOURCE).revision == source.revision
    assert service.get(Side.TARGET).revision == target.revision

    app.file_uploader(key="Source_upload").set_value(
        ("new.xlsx", workbook_bytes(), "application/octet-stream")
    ).run()
    assert "automatically selected: Visible Sheet" in app.text[1].value
    assert service.get(Side.TARGET).delimiter == "\t"
    app.file_uploader(key="Source_upload").clear().run()
    assert not app.exception and app.info[-1].value == "Source file missing."
    assert service.get(Side.TARGET).ready


def test_errors_are_side_specific_and_do_not_start_downstream_work():
    app = AppTest.from_file(str(APP_PATH)).run()
    app.file_uploader(key="Source_upload").upload("broken.xlsx", b"synthetic private bytes").run()
    assert not app.exception
    assert "unencrypted .xlsx" in app.error[0].value
    assert "synthetic private bytes" not in app.error[0].value
    assert "invalid selection" in app.warning[-1].value
    assert not app.button and not app.dataframe
