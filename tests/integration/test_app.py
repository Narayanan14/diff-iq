from importlib.metadata import version
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[2] / "app" / "main.py"


def test_foundation_screen_displays_product_identity_and_status() -> None:
    app = AppTest.from_file(str(APP_PATH)).run()

    assert not app.exception
    assert [title.value for title in app.title] == ["DiffIQ"]
    assert [subtitle.value for subtitle in app.subheader] == ["Compare. Validate. Reconcile."]
    assert any("configurable data reconciliation platform" in item.value for item in app.markdown)
    assert [caption.value for caption in app.caption] == [f"Version {version('diff-iq')}"]
    assert any("Reconciliation is not yet available." in item.value for item in app.info)
    assert not app.get("file_uploader")
    assert not app.button
