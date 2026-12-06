import re
import subprocess
import sys
from importlib.metadata import version

import diffiq


def test_package_version_matches_installed_metadata() -> None:
    assert re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", diffiq.__version__)
    assert diffiq.__version__ == version("diff-iq")


def test_package_import_does_not_load_presentation() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import diffiq; "
            "print(any(name.split('.', 1)[0] == 'streamlit' for name in sys.modules))",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=20,
    )

    assert result.stdout.strip() == "False"
